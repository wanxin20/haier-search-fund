"""Authentication routes: login, register (admin only), refresh, logout, me, change-password."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_role
from apps.server.models.user import User
from apps.server.models.enums import UserRole
from apps.server.services.auth_service import AuthService
from apps.server.schemas.auth import (
    LoginRequest, RegisterRequest, RefreshRequest, ChangePasswordRequest,
    UserResponse, TokenResponse,
)
from apps.server.schemas.common import MessageResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await AuthService.login(db, body.username, body.password)


@router.post("/register")
async def register(
    body: RegisterRequest,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """创建用户（仅管理员可操作）"""
    user = await AuthService.register(
        db, body.username, body.email, body.password, body.display_name, body.role
    )
    return UserResponse(
        id=str(user.id),
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        status=user.status,
    )


@router.post("/refresh")
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await AuthService.refresh(db, body.refresh_token)


@router.post("/logout")
async def logout() -> MessageResponse:
    """Client-side token deletion; server is stateless."""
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
    )


@router.put("/password")
async def change_password(
    body: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await AuthService.change_password(
        db, current_user, body.old_password, body.new_password
    )
    return MessageResponse(detail="Password changed")
