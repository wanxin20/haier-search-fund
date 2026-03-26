"""Roles and permissions introspection routes."""

from fastapi import APIRouter, Depends

from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import ROLE_PERMISSIONS
from apps.server.models.user import User
from apps.server.schemas.role import MyPermissionsResponse

router = APIRouter(prefix="/api/roles", tags=["roles"])


@router.get("/")
async def list_roles(_user: User = Depends(get_current_user)) -> dict[str, list[str]]:
    """Return all roles and their permissions."""
    return {
        role: sorted(perms)
        for role, perms in ROLE_PERMISSIONS.items()
    }


@router.get("/me")
async def my_permissions(current_user: User = Depends(get_current_user)) -> MyPermissionsResponse:
    """Return the current user's role and its permissions."""
    perms = ROLE_PERMISSIONS.get(current_user.role, set())
    return MyPermissionsResponse(role=current_user.role, permissions=sorted(perms))
