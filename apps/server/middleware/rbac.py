"""Role-Based Access Control (RBAC) dependency factory.

权限映射与 shared/schemas/conventions.json 保持一致。
角色层级：super_admin > admin > group_leader > developer > user
"""

from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Depends, HTTPException, status

from apps.server.models.user import User
from apps.server.models.enums import UserRole
from apps.server.middleware.auth import get_current_user

# 权限映射——与 conventions.json 中 x-user-roles.permissions 对齐
ROLE_PERMISSIONS: dict[str, set[str]] = {
    UserRole.SUPER_ADMIN: {"*"},  # 通配，拥有所有权限
    UserRole.ADMIN: {
        "user:read", "user:write", "user:manage",
        "skill:read", "skill:write", "skill:install", "skill:submit", "skill:review", "skill:publish", "skill:archive",
        "admin:dashboard", "admin:audit", "admin:config",
        "workspace:read", "workspace:write", "workspace:manage_members",
        "project:read", "project:write",
        "file:read", "file:write",
        "memory:read", "memory:write",
        "workflow:read", "workflow:write",
    },
    UserRole.GROUP_LEADER: {
        # 组长：可创建工作空间、管理成员、在自己的工作空间下创建和管理项目
        "workspace:read", "workspace:write", "workspace:manage_members",
        "project:read", "project:write",
        "file:read", "file:write",
        "memory:read", "memory:write",
        "workflow:read", "workflow:write",
        "skill:read", "skill:install",
    },
    UserRole.DEVELOPER: {
        "workspace:read",
        "project:read", "project:write",
        "file:read", "file:write",
        "memory:read", "memory:write",
        "workflow:read", "workflow:write",
        "skill:read", "skill:write", "skill:install", "skill:submit",
    },
    UserRole.USER: {
        "workspace:read",
        "project:read", "project:write",
        "file:read", "file:write",
        "memory:read", "memory:write",
        "workflow:read", "workflow:write",
        "skill:read", "skill:install",
    },
}


def _has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or permission in perms


def require_role(*allowed_roles: str) -> Callable[..., Coroutine[Any, Any, User]]:
    """FastAPI dependency that checks whether the current user has one of the allowed roles."""

    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not allowed. Required: {allowed_roles}",
            )
        return current_user

    return _check


def require_permission(permission: str) -> Callable[..., Coroutine[Any, Any, User]]:
    """FastAPI dependency that checks whether the current user's role includes a specific permission."""

    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if not _has_permission(current_user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{permission}' denied for role '{current_user.role}'",
            )
        return current_user

    return _check
