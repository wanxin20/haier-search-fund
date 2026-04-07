"""JWT creation and verification utilities + FastAPI dependencies."""

from __future__ import annotations

import uuid as _uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.config import settings
from apps.server.db.session import get_db
from apps.server.middleware.errors import UnauthorizedError
from apps.server.models.user import User
from apps.server.models.enums import UserStatus
from apps.server.schemas.auth import TokenPayload

_bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(user_id: str, role: str) -> str:
    """创建短期 JWT access token，包含 jti 用于服务端撤销。"""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "jti": _uuid.uuid4().hex,
        "sub": user_id,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_access_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: str) -> str:
    """创建长期 JWT refresh token，包含 jti 用于一次性使用校验。"""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "jti": _uuid.uuid4().hex,
        "sub": user_id,
        "type": "refresh",
        "iat": now,
        "exp": now + timedelta(days=settings.jwt_refresh_expire_days),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def verify_token(
    token: str,
    expected_type: str = "access",
    db: AsyncSession | None = None,
) -> TokenPayload:
    """解码并验证 JWT token。当提供 db 时，同时检查 Token 是否在黑名单中。"""
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError(code="TOKEN_EXPIRED", message="Token 已过期")
    except jwt.InvalidTokenError:
        raise UnauthorizedError(code="INVALID_TOKEN", message="无效的 Token")

    if payload.get("type") != expected_type:
        raise UnauthorizedError(
            code="INVALID_TOKEN_TYPE",
            message=f"需要 {expected_type} 类型的 Token",
        )

    # 检查黑名单（需要 db session）
    jti = payload.get("jti")
    if jti and db is not None:
        from apps.server.models.token_blacklist import TokenBlacklist

        result = await db.execute(
            select(TokenBlacklist.id).where(TokenBlacklist.jti == jti)
        )
        if result.scalar_one_or_none() is not None:
            raise UnauthorizedError(code="TOKEN_REVOKED", message="Token 已被撤销")

    return TokenPayload(**payload)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """FastAPI dependency that resolves the authenticated user from the Bearer token."""
    if credentials is None:
        raise UnauthorizedError(code="NOT_AUTHENTICATED", message="未提供认证信息")

    payload = await verify_token(credentials.credentials, expected_type="access", db=db)
    user_id = payload.sub
    if not user_id:
        raise UnauthorizedError(code="INVALID_TOKEN", message="Token 载荷无效")

    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()
    if user is None or user.status != UserStatus.ACTIVE:
        raise UnauthorizedError(code="USER_INACTIVE", message="用户不存在或已被禁用")
    return user
