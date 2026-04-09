"""Authentication service: login, registration, password management, token revocation."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

import bcrypt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.auth import (
    create_access_token,
    create_refresh_token,
    verify_token,
)
from apps.server.middleware.errors import AppError, ConflictError
from apps.server.models.enums import AuthSource, UserRole, UserStatus
from apps.server.models.token_blacklist import TokenBlacklist
from apps.server.models.user import User
from apps.server.schemas.auth import TokenResponse, UserResponse
from apps.server.utils.audit import add_audit_log

logger = logging.getLogger(__name__)

# 用于时序攻击缓解：当用户不存在时，仍然执行一次 bcrypt 比较以保持响应时间一致
_DUMMY_HASH = bcrypt.hashpw(b"dummy-timing-placeholder", bcrypt.gensalt()).decode()

# ── 账户锁定配置 ─────────────────────────────────────────────
_MAX_FAILED_ATTEMPTS = 10  # 最大连续失败次数
_LOCKOUT_DURATION_MINUTES = 60  # 锁定时长（分钟）


class AuthService:
    # ── 密码工具 ─────────────────────────────────────────────

    @staticmethod
    def hash_password(plain: str) -> str:
        return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()

    @staticmethod
    def verify_password(plain: str, hashed: str) -> bool:
        return bcrypt.checkpw(plain.encode(), hashed.encode())

    # ── 注册 ─────────────────────────────────────────────────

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

    # ── 登录 ─────────────────────────────────────────────────

    @staticmethod
    async def login(
        db: AsyncSession,
        username: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> TokenResponse:
        """登录认证，包含账户锁定检查、时序攻击缓解和审计日志记录。"""
        now = datetime.now(timezone.utc)
        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()

        # 无论用户是否存在都执行 bcrypt 计算，缓解时序攻击
        password_hash = user.password_hash if user else _DUMMY_HASH
        password_valid = AuthService.verify_password(password, password_hash)

        if not user:
            await AuthService._fail_login(
                db,
                username=username,
                reason="用户不存在",
                code="LOGIN_FAILED",
                message="用户名或密码错误",
                status_code=401,
                ip_address=ip_address,
                user_agent=user_agent,
            )

        # SSO 用户禁止本地密码登录
        if user.auth_source == AuthSource.IAMA and not user.password_hash:
            await AuthService._fail_login(
                db,
                username=username,
                user_id=user.id,
                reason="SSO 用户尝试本地密码登录",
                code="SSO_USER_LOCAL_LOGIN",
                message="该账号已绑定海尔统一身份认证，请使用 SSO 登录",
                status_code=403,
                ip_address=ip_address,
                user_agent=user_agent,
            )

        if user.locked_until and user.locked_until > now:
            remaining = max(1, int((user.locked_until - now).total_seconds() / 60))
            await AuthService._fail_login(
                db,
                username=username,
                user_id=user.id,
                reason=f"账户已锁定，剩余 {remaining} 分钟",
                code="ACCOUNT_LOCKED",
                message=f"账户已锁定，请 {remaining} 分钟后重试",
                status_code=403,
                ip_address=ip_address,
                user_agent=user_agent,
            )

        if not password_valid:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= _MAX_FAILED_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=_LOCKOUT_DURATION_MINUTES)
                logger.warning(
                    "账户锁定: username=%s, 连续失败 %d 次，锁定 %d 分钟",
                    username,
                    user.failed_login_attempts,
                    _LOCKOUT_DURATION_MINUTES,
                )
            await AuthService._fail_login(
                db,
                username=username,
                user_id=user.id,
                reason=f"密码错误（第 {user.failed_login_attempts} 次）",
                code="LOGIN_FAILED",
                message="用户名或密码错误",
                status_code=401,
                ip_address=ip_address,
                user_agent=user_agent,
            )

        if user.status != UserStatus.ACTIVE:
            await AuthService._fail_login(
                db,
                username=username,
                user_id=user.id,
                reason="账户已被禁用",
                code="ACCOUNT_DISABLED",
                message="账户已被禁用",
                status_code=403,
                ip_address=ip_address,
                user_agent=user_agent,
            )

        # 登录成功，重置失败计数
        user.failed_login_attempts = 0
        user.locked_until = None
        await db.flush()

        access_token = create_access_token(str(user.id), user.role)
        refresh_token = create_refresh_token(str(user.id))

        AuthService._add_login_audit(
            db,
            username=username,
            user_id=user.id,
            success=True,
            ip_address=ip_address,
            user_agent=user_agent,
        )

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
                auth_source=user.auth_source,
            ),
        )

    # ── 刷新 Token ───────────────────────────────────────────

    @staticmethod
    async def refresh(db: AsyncSession, refresh_token: str) -> TokenResponse:
        """刷新 Token，旧 refresh token 立即失效（一次性使用）。

        SSO 用户刷新时额外校验 IAMA token 是否仍有效。
        """
        payload = await verify_token(refresh_token, expected_type="refresh", db=db)
        user_id = payload.sub
        result = await db.execute(select(User).where(User.id == UUID(user_id)))
        user = result.scalar_one_or_none()
        if not user or user.status != UserStatus.ACTIVE:
            raise AppError(
                code="REFRESH_TOKEN_EXPIRED",
                message="刷新令牌已过期",
                status_code=401,
            )

        # SSO 用户：刷新时校验 IAMA token 有效性
        if user.auth_source == AuthSource.IAMA and user.iama_access_token:
            from apps.server.services.iama_service import IAMAService

            iama_valid = await IAMAService.check_token(user.iama_access_token)
            if not iama_valid:
                logger.warning(
                    "SSO 用户 IAMA token 已失效，拒绝刷新: username=%s",
                    user.username,
                )
                user.iama_access_token = None
                raise AppError(
                    code="IAMA_TOKEN_EXPIRED",
                    message="海尔认证已过期，请重新通过 SSO 登录",
                    status_code=401,
                )

        if payload.jti:
            await AuthService._blacklist_token(
                db,
                jti=payload.jti,
                token_type="refresh",
                user_id=user.id,
                expires_at=datetime.fromtimestamp(payload.exp, tz=timezone.utc),
            )

        new_access = create_access_token(str(user.id), user.role)
        new_refresh = create_refresh_token(str(user.id))
        return TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            token_type="bearer",
        )

    # ── 登出 ─────────────────────────────────────────────────

    @staticmethod
    async def logout(
        db: AsyncSession,
        access_token: str,
        refresh_token: str | None = None,
    ) -> None:
        """服务端登出：将 access token（和可选的 refresh token）加入黑名单。"""
        for token, token_type in [
            (access_token, "access"),
            (refresh_token, "refresh"),
        ]:
            if not token:
                continue
            try:
                payload = await verify_token(token, expected_type=token_type)
                if payload.jti:
                    await AuthService._blacklist_token(
                        db,
                        jti=payload.jti,
                        token_type=token_type,
                        user_id=UUID(payload.sub) if payload.sub else None,
                        expires_at=datetime.fromtimestamp(payload.exp, tz=timezone.utc),
                    )
            except Exception:
                # Token 已过期/无效/已撤销，或重复登出导致 jti 冲突，均可忽略
                pass

        await db.flush()

    # ── 修改密码 ─────────────────────────────────────────────

    @staticmethod
    async def change_password(
        db: AsyncSession,
        user: User,
        old_password: str,
        new_password: str,
    ) -> None:
        if not AuthService.verify_password(old_password, user.password_hash):
            raise AppError(
                code="INVALID_PARAMETER",
                message="原密码错误",
                status_code=400,
            )
        user.password_hash = AuthService.hash_password(new_password)
        await db.flush()

    # ── 内部工具方法 ─────────────────────────────────────────

    @staticmethod
    async def _fail_login(
        db: AsyncSession,
        *,
        username: str,
        user_id: UUID | None = None,
        reason: str,
        code: str,
        message: str,
        status_code: int,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        """记录登录失败审计日志，提交事务后抛出异常。

        get_db() 遇异常会 rollback，所以必须在 raise 前显式 commit，
        确保失败计数和审计日志持久化。
        """
        logger.warning("登录失败: username=%s, 原因=%s", username, reason)
        AuthService._add_login_audit(
            db,
            username=username,
            user_id=user_id,
            success=False,
            reason=reason,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await db.commit()
        raise AppError(code=code, message=message, status_code=status_code)

    @staticmethod
    async def _blacklist_token(
        db: AsyncSession,
        *,
        jti: str,
        token_type: str,
        user_id: UUID | None,
        expires_at: datetime,
    ) -> None:
        """将指定 Token 的 jti 写入黑名单，已存在则跳过。"""
        existing = await db.execute(
            select(TokenBlacklist.id).where(TokenBlacklist.jti == jti)
        )
        if existing.scalar_one_or_none() is not None:
            return
        entry = TokenBlacklist(
            jti=jti,
            token_type=token_type,
            user_id=user_id,
            expires_at=expires_at,
        )
        db.add(entry)

    @staticmethod
    def _add_login_audit(
        db: AsyncSession,
        *,
        username: str,
        user_id: UUID | None = None,
        success: bool,
        reason: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        """将登录事件写入 audit_logs 表（仅 add 到 session，不 flush）。"""
        detail: dict[str, object] = {
            "username": username,
            "success": success,
        }
        if reason:
            detail["reason"] = reason

        add_audit_log(
            db,
            user_id=user_id,
            action="LOGIN_SUCCESS" if success else "LOGIN_FAILED",
            resource_type="auth",
            resource_id=username,
            detail=detail,
            ip_address=ip_address,
            user_agent=user_agent,
        )
