"""Authentication routes: login, register (admin only), refresh, logout, me, change-password."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import ForbiddenError
from apps.server.middleware.rbac import require_role
from apps.server.models.enums import UserRole
from apps.server.models.user import User
from apps.server.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from apps.server.schemas.common import MessageResponse
from apps.server.services.auth_service import AuthService
from apps.server.utils.request import get_client_ip, get_user_agent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)
    result = await AuthService.login(
        db, body.username, body.password,
        ip_address=ip_address, user_agent=user_agent,
    )
    logger.info("用户登录成功: username=%s", body.username)
    return result


@router.post("/register")
async def register(
    body: RegisterRequest,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """创建用户（仅管理员可操作）"""
    # B2: 仅 SUPER_ADMIN 可创建 SUPER_ADMIN 用户
    if body.role == UserRole.SUPER_ADMIN and _admin.role != UserRole.SUPER_ADMIN:
        raise ForbiddenError(code="ROLE_ESCALATION", message="仅超级管理员可创建超级管理员账户")
    user = await AuthService.register(
        db, body.username, body.email, body.password, body.display_name, body.role,
    )
    logger.info(
        "创建用户: username=%s, role=%s, by admin=%s",
        body.username, body.role, _admin.username,
    )
    return UserResponse(
        id=str(user.id),
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        status=user.status,
        auth_source=user.auth_source,
    )


@router.post("/refresh")
async def refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    return await AuthService.refresh(db, body.refresh_token)


@router.post("/logout")
async def logout(
    body: LogoutRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """服务端登出：将 Token 加入黑名单使其立即失效。"""
    await AuthService.logout(db, body.access_token, body.refresh_token)
    return MessageResponse(detail="Logged out")


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        id=str(current_user.id),
        username=current_user.username,
        email=current_user.email,
        display_name=current_user.display_name,
        role=current_user.role,
        status=current_user.status,
        auth_source=current_user.auth_source,
    )


@router.put("/password")
async def change_password(
    body: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await AuthService.change_password(
        db, current_user, body.old_password, body.new_password,
    )
    logger.info("用户修改密码: user=%s", current_user.username)
    return MessageResponse(detail="Password changed")
