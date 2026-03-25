"""Authentication service: login, registration, password management."""

from uuid import UUID

import bcrypt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.auth import create_access_token, create_refresh_token, verify_token
from apps.server.middleware.errors import AppError, NotFoundError
from apps.server.models.user import User
from apps.server.models.enums import UserRole, UserStatus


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
            raise AppError(status_code=409, detail="Username or email already exists")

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
    async def login(db: AsyncSession, username: str, password: str) -> dict:
        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if not user or not AuthService.verify_password(password, user.password_hash):
            raise AppError(status_code=401, detail="Invalid credentials")
        if user.status != UserStatus.ACTIVE:
            raise AppError(status_code=403, detail="Account is not active")

        access_token = create_access_token(str(user.id), user.role)
        refresh_token = create_refresh_token(str(user.id))
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user_id": str(user.id),
            "role": user.role,
        }

    @staticmethod
    async def refresh(db: AsyncSession, refresh_token: str) -> dict:
        payload = verify_token(refresh_token, expected_type="refresh")
        user_id = payload["sub"]
        result = await db.execute(select(User).where(User.id == UUID(user_id)))
        user = result.scalar_one_or_none()
        if not user or user.status != UserStatus.ACTIVE:
            raise AppError(status_code=401, detail="User not found or inactive")

        new_access = create_access_token(str(user.id), user.role)
        new_refresh = create_refresh_token(str(user.id))
        return {
            "access_token": new_access,
            "refresh_token": new_refresh,
            "token_type": "bearer",
        }

    @staticmethod
    async def change_password(
        db: AsyncSession, user: User, old_password: str, new_password: str
    ) -> None:
        if not AuthService.verify_password(old_password, user.password_hash):
            raise AppError(status_code=400, detail="Old password is incorrect")
        user.password_hash = AuthService.hash_password(new_password)
        await db.flush()
