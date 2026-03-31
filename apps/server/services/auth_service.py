"""Authentication service: login, registration, password management."""

import logging
from uuid import UUID

import bcrypt

logger = logging.getLogger(__name__)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.auth import create_access_token, create_refresh_token, verify_token
from apps.server.middleware.errors import AppError, ConflictError
from apps.server.models.user import User
from apps.server.models.enums import UserRole, UserStatus
from apps.server.schemas.auth import TokenResponse, UserResponse


class AuthService:
    @staticmethod
    def hash_password(plain: str) -> str:
        return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()

    @staticmethod
    def verify_password(plain: str, hashed: str) -> bool:
        return bcrypt.checkpw(plain.encode(), hashed.encode())

    @staticmethod
    async def register(
        db: AsyncSession,
        username: str,
        email: str,
        password: str,
        display_name: str | None = None,
        role: str = UserRole.USER,
    ) -> User:
        existing = await db.execute(
            select(User).where((User.username == username) | (User.email == email))
        )
        if existing.scalar_one_or_none():
            raise ConflictError(message="用户名或邮箱已存在")

        user = User(
            username=username,
            email=email,
            password_hash=AuthService.hash_password(password),
            display_name=display_name,
            role=role,
        )
        db.add(user)
        await db.flush()
        return user

    @staticmethod
    async def login(db: AsyncSession, username: str, password: str) -> TokenResponse:
        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if not user or not AuthService.verify_password(password, user.password_hash):
            logger.warning("登录失败: username=%s, 原因=用户名或密码错误", username)
            raise AppError(code="LOGIN_FAILED", message="用户名或密码错误", status_code=401)
        if user.status != UserStatus.ACTIVE:
            logger.warning("登录失败: username=%s, 原因=账户已被禁用", username)
            raise AppError(code="ACCOUNT_DISABLED", message="账户已被禁用", status_code=403)

        access_token = create_access_token(str(user.id), user.role)
        refresh_token = create_refresh_token(str(user.id))
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            user=UserResponse(
                id=str(user.id),
                username=user.username,
                email=user.email,
                display_name=user.display_name,
                role=user.role,
                status=user.status,
            ),
        )

    @staticmethod
    async def refresh(db: AsyncSession, refresh_token: str) -> TokenResponse:
        payload = verify_token(refresh_token, expected_type="refresh")
        user_id = payload.sub
        result = await db.execute(select(User).where(User.id == UUID(user_id)))
        user = result.scalar_one_or_none()
        if not user or user.status != UserStatus.ACTIVE:
            raise AppError(code="REFRESH_TOKEN_EXPIRED", message="刷新令牌已过期", status_code=401)

        new_access = create_access_token(str(user.id), user.role)
        new_refresh = create_refresh_token(str(user.id))
        return TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            token_type="bearer",
        )

    @staticmethod
    async def change_password(
        db: AsyncSession, user: User, old_password: str, new_password: str
    ) -> None:
        if not AuthService.verify_password(old_password, user.password_hash):
            raise AppError(code="INVALID_PARAMETER", message="原密码错误", status_code=400)
        user.password_hash = AuthService.hash_password(new_password)
        await db.flush()
