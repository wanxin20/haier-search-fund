"""User CRUD routes (admin only)."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.rbac import require_role
from apps.server.models.user import User
from apps.server.models.enums import UserRole, UserStatus
from apps.server.services.user_service import UserService

router = APIRouter(prefix="/api/users", tags=["users"])


class UserUpdate(BaseModel):
    display_name: str | None = None
    role: UserRole | None = None
    status: UserStatus | None = None


@router.get("/")
async def list_users(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    role: str | None = None,
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    users, total = await UserService.list_users(db, offset=offset, limit=limit, role=role)
    return {
        "items": [
            {
                "id": str(u.id),
                "username": u.username,
                "email": u.email,
                "display_name": u.display_name,
                "role": u.role,
                "status": u.status,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ],
        "total": total,
    }


@router.get("/{user_id}")
async def get_user(
    user_id: UUID,
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    u = await UserService.get_user(db, user_id)
    return {
        "id": str(u.id),
        "username": u.username,
        "email": u.email,
        "display_name": u.display_name,
        "role": u.role,
        "status": u.status,
    }


@router.patch("/{user_id}")
async def update_user(
    user_id: UUID,
    body: UserUpdate,
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    u = await UserService.update_user(db, user_id, **body.model_dump(exclude_none=True))
    return {"id": str(u.id), "detail": "Updated"}


@router.delete("/{user_id}")
async def delete_user(
    user_id: UUID,
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    await UserService.delete_user(db, user_id)
    return {"detail": "Deleted"}
