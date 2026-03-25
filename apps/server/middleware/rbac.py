"""Role-Based Access Control (RBAC) dependency factory."""

from functools import wraps
from typing import Callable

from fastapi import Depends, HTTPException, status

from apps.server.models.user import User
from apps.server.models.enums import UserRole
from apps.server.middleware.auth import get_current_user

# Role hierarchy: admin > reviewer > user > viewer
ROLE_PERMISSIONS: dict[str, set[str]] = {
    UserRole.ADMIN: {
        "users:read", "users:write", "users:delete",
        "projects:read", "projects:write", "projects:delete",
        "workspaces:read", "workspaces:write", "workspaces:delete",
        "files:read", "files:write", "files:delete",
        "skills:read", "skills:write", "skills:delete", "skills:review",
        "memory:read", "memory:write", "memory:delete",
        "workflows:read", "workflows:write", "workflows:delete",
        "admin:read", "admin:write",
        "config:read", "config:write",
        "audit:read",
    },
    UserRole.REVIEWER: {
        "projects:read", "projects:write",
        "workspaces:read", "workspaces:write",
        "files:read", "files:write",
        "skills:read", "skills:write", "skills:review",
        "memory:read", "memory:write",
        "workflows:read", "workflows:write",
    },
    UserRole.USER: {
        "projects:read", "projects:write",
        "workspaces:read", "workspaces:write",
        "files:read", "files:write",
        "skills:read", "skills:write",
        "memory:read", "memory:write",
        "workflows:read", "workflows:write",
    },
    UserRole.VIEWER: {
        "projects:read",
        "workspaces:read",
        "files:read",
        "skills:read",
        "memory:read",
        "workflows:read",
    },
}


def _has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    return permission in perms


def require_role(*allowed_roles: str) -> Callable:
    """FastAPI dependency that checks whether the current user has one of the allowed roles."""

    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not allowed. Required: {allowed_roles}",
            )
        return current_user

    return _check


def require_permission(permission: str) -> Callable:
    """FastAPI dependency that checks whether the current user's role includes a specific permission."""

    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if not _has_permission(current_user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{permission}' denied for role '{current_user.role}'",
            )
        return current_user

    return _check
