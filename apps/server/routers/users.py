"""User CRUD routes (admin only, with self-view support)."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import ForbiddenError
from apps.server.middleware.rbac import require_role
from apps.server.models.enums import UserRole
from apps.server.models.user import User
from apps.server.schemas.auth import UserResponse
from apps.server.schemas.common import IdResponse, MessageResponse
from apps.server.schemas.user import (
    ResetPasswordRequest,
    RoleUpdate,
    StatusUpdate,
    UserListItem,
    UserListResponse,
    UserRoleResponse,
    UserStatusResponse,
    UserUpdate,
)
from apps.server.services.auth_service import AuthService
from apps.server.services.user_service import UserService
from apps.server.utils.audit import add_audit_log

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("")
async def list_users(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    role: str | None = None,
    keyword: str | None = Query(None, description="关键字搜索：用户名/邮箱/显示名"),
    _admin: User = Depends(
        require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.GROUP_LEADER)
    ),
    db: AsyncSession = Depends(get_db),
) -> UserListResponse:
    users, total = await UserService.list_users(
        db, offset=offset, limit=limit, role=role, keyword=keyword
    )
    return UserListResponse(
        items=[
            UserListItem(
                id=str(u.id),
                username=u.username,
                email=u.email,
                display_name=u.display_name,
                role=u.role,
                status=u.status,
                created_at=u.created_at.isoformat() if u.created_at else None,
            )
            for u in users
        ],
        total=total,
    )


@router.get("/{user_id}")
async def get_user(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserListItem:
    if str(current_user.id) != str(user_id) and current_user.role not in (
        UserRole.ADMIN,
        UserRole.SUPER_ADMIN,
    ):
        raise ForbiddenError(message="只能查看自己的信息")
    u = await UserService.get_user(db, user_id)
    return UserListItem(
        id=str(u.id),
        username=u.username,
        email=u.email,
        display_name=u.display_name,
        role=u.role,
        status=u.status,
        created_at=u.created_at.isoformat() if u.created_at else None,
    )


@router.patch("/{user_id}")
async def update_user(
    user_id: UUID,
    body: UserUpdate,
    request: Request,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> IdResponse:
    # B1: 角色变更仅 SUPER_ADMIN 可操作
    if body.role is not None and _admin.role != UserRole.SUPER_ADMIN:
        raise ForbiddenError(
            code="ROLE_CHANGE_DENIED", message="仅超级管理员可修改用户角色"
        )
    # F2: 禁止修改自己的角色（防止自我降级锁死）
    if body.role is not None and str(_admin.id) == str(user_id):
        raise ForbiddenError(code="SELF_ROLE_CHANGE", message="不能修改自己的角色")
    u = await UserService.update_user(
        db,
        user_id,
        display_name=body.display_name,
        email=body.email,
        role=body.role,
    )
    changed_fields = body.model_dump(exclude_none=True)
    logger.info("编辑用户: user_id=%s, fields=%s, by admin=%s", user_id, changed_fields, _admin.username)
    add_audit_log(
        db, user_id=_admin.id, action="USER_UPDATE",
        resource_type="users", resource_id=str(user_id),
        detail={"changed_fields": changed_fields},
        request=request,
    )
    return IdResponse(id=str(u.id), detail="Updated")


@router.delete("/{user_id}")
async def delete_user(
    user_id: UUID,
    request: Request,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    target = await UserService.get_user(db, user_id)
    if target.role == UserRole.SUPER_ADMIN:
        raise ForbiddenError("超级管理员不可删除")
    target_username = target.username  # 删除前缓存，避免 ORM detached 状态报错
    await UserService.delete_user(db, user_id)
    logger.info("删除用户: user_id=%s, by admin=%s", user_id, _admin.username)
    add_audit_log(
        db, user_id=_admin.id, action="USER_DELETE",
        resource_type="users", resource_id=str(user_id),
        detail={"target_username": target_username},
        request=request,
    )
    return MessageResponse(detail="Deleted")


@router.put("/{user_id}/status")
async def update_user_status(
    user_id: UUID,
    body: StatusUpdate,
    request: Request,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> UserStatusResponse:
    """启用/禁用用户"""
    old_user = await UserService.get_user(db, user_id)
    if old_user.role == UserRole.SUPER_ADMIN:
        raise ForbiddenError("超级管理员不可禁用")
    old_status = old_user.status
    u = await UserService.update_user(db, user_id, status=body.status)
    logger.info("用户状态变更: user_id=%s, status=%s, by admin=%s", user_id, body.status, _admin.username)
    add_audit_log(
        db, user_id=_admin.id, action="USER_STATUS_CHANGE",
        resource_type="users", resource_id=str(user_id),
        detail={"old_status": old_status, "new_status": body.status},
        request=request,
    )
    return UserStatusResponse(id=str(u.id), status=u.status)


@router.put("/{user_id}/role")
async def update_user_role(
    user_id: UUID,
    body: RoleUpdate,
    request: Request,
    _admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> UserRoleResponse:
    """分配角色（仅 super_admin）"""
    if str(_admin.id) == str(user_id):
        raise ForbiddenError(code="SELF_ROLE_CHANGE", message="不能修改自己的角色")
    old_user = await UserService.get_user(db, user_id)
    old_role = old_user.role
    u = await UserService.update_user(db, user_id, role=body.role)
    logger.info("用户角色变更: user_id=%s, role=%s, by admin=%s", user_id, body.role, _admin.username)
    add_audit_log(
        db, user_id=_admin.id, action="USER_ROLE_CHANGE",
        resource_type="users", resource_id=str(user_id),
        detail={"old_role": old_role, "new_role": body.role},
        request=request,
    )
    return UserRoleResponse(id=str(u.id), role=u.role)


@router.put("/{user_id}/reset-password")
async def reset_password(
    user_id: UUID,
    body: ResetPasswordRequest,
    request: Request,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """管理员重置用户密码（不需要旧密码）。"""
    hashed = AuthService.hash_password(body.new_password)
    await UserService.reset_password(db, user_id, hashed)
    logger.info("管理员重置密码: user_id=%s, by admin=%s", user_id, _admin.username)
    add_audit_log(
        db, user_id=_admin.id, action="USER_PASSWORD_RESET",
        resource_type="users", resource_id=str(user_id),
        detail={"target_user_id": str(user_id)},
        request=request,
    )
    return MessageResponse(detail="密码已重置")
