"""Workspace CRUD routes."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.services.project_service import WorkspaceService

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


class WorkspaceCreate(BaseModel):
    name: str
    description: str | None = None


class WorkspaceUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


def _ws_dict(ws) -> dict:
    return {
        "id": str(ws.id),
        "name": ws.name,
        "description": ws.description,
        "owner_id": str(ws.owner_id),
        "created_at": ws.created_at.isoformat() if ws.created_at else None,
        "updated_at": ws.updated_at.isoformat() if ws.updated_at else None,
    }


@router.get("/")
async def list_workspaces(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items, total = await WorkspaceService.list_workspaces(db, current_user, offset, limit)
    return {"items": [_ws_dict(w) for w in items], "total": total}


@router.post("/")
async def create_workspace(
    body: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws = await WorkspaceService.create_workspace(db, current_user.id, body.name, body.description)
    return _ws_dict(ws)


@router.get("/{workspace_id}")
async def get_workspace(
    workspace_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws = await WorkspaceService.get_workspace(db, workspace_id)
    return _ws_dict(ws)


@router.patch("/{workspace_id}")
async def update_workspace(
    workspace_id: UUID,
    body: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws = await WorkspaceService.update_workspace(
        db, workspace_id, current_user, **body.model_dump(exclude_none=True)
    )
    return _ws_dict(ws)


@router.delete("/{workspace_id}")
async def delete_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService.delete_workspace(db, workspace_id, current_user)
    return {"detail": "Deleted"}
