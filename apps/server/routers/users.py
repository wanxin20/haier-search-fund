"""User CRUD routes (admin only, with self-view support)."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_role
from apps.server.middleware.errors import ForbiddenError
from apps.server.models.user import User
from apps.server.models.enums import UserRole, UserStatus
from apps.server.services.user_service import UserService

router = APIRouter(prefix="/api/users", tags=["users"])


class UserUpdate(BaseModel):
    display_name: str | None = None


class StatusUpdate(BaseModel):
    status: UserStatus


class RoleUpdate(BaseModel):
    role: UserRole


def _user_dict(u: User) -> dict:
    return {
        "id": str(u.id),
        "username": u.username,
        "email": u.email,
        "display_name": u.display_name,
        "role": u.role,
        "status": u.status,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


@router.get("/")
async def list_users(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    role: str | None = None,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    users, total = await UserService.list_users(db, offset=offset, limit=limit, role=role)
    return {"items": [_user_dict(u) for u in users], "total": total}


@router.get("/{user_id}")
async def get_user(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # 本人可查看自己，admin 可查看任何人
    if str(current_user.id) != str(user_id) and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        raise ForbiddenError(message="只能查看自己的信息")
    u = await UserService.get_user(db, user_id)
    return _user_dict(u)


@router.patch("/{user_id}")
async def update_user(
    user_id: UUID,
    body: UserUpdate,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    u = await UserService.update_user(db, user_id, **body.model_dump(exclude_none=True))
    return {"id": str(u.id), "detail": "Updated"}


@router.delete("/{user_id}")
async def delete_user(
    user_id: UUID,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    await UserService.delete_user(db, user_id)
    return {"detail": "Deleted"}


@router.put("/{user_id}/status")
async def update_user_status(
    user_id: UUID,
    body: StatusUpdate,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """启用/禁用用户"""
    u = await UserService.update_user(db, user_id, status=body.status)
    return {"id": str(u.id), "status": u.status}


@router.put("/{user_id}/role")
async def update_user_role(
    user_id: UUID,
    body: RoleUpdate,
    _admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """分配角色（仅 super_admin）"""
    u = await UserService.update_user(db, user_id, role=body.role)
    return {"id": str(u.id), "role": u.role}
