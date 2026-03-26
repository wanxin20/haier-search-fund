"""Workspace CRUD routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.models.workspace import Workspace
from apps.server.services.project_service import WorkspaceService
from apps.server.schemas.workspace import (
    WorkspaceCreate, WorkspaceUpdate, WorkspaceResponse, WorkspaceListResponse,
)
from apps.server.schemas.common import MessageResponse

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


def _to_workspace_response(ws: Workspace) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=str(ws.id),
        name=ws.name,
        description=ws.description,
        owner_id=str(ws.owner_id),
        created_at=ws.created_at.isoformat() if ws.created_at else None,
        updated_at=ws.updated_at.isoformat() if ws.updated_at else None,
    )


@router.get("/")
async def list_workspaces(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceListResponse:
    items, total = await WorkspaceService.list_workspaces(db, current_user, offset, limit)
    return WorkspaceListResponse(
        items=[_to_workspace_response(w) for w in items],
        total=total,
    )


@router.post("/")
async def create_workspace(
    body: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    ws = await WorkspaceService.create_workspace(db, current_user.id, body.name, body.description)
    return _to_workspace_response(ws)


@router.get("/{workspace_id}")
async def get_workspace(
    workspace_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    ws = await WorkspaceService.get_workspace(db, workspace_id)
    return _to_workspace_response(ws)


@router.patch("/{workspace_id}")
async def update_workspace(
    workspace_id: UUID,
    body: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    ws = await WorkspaceService.update_workspace(
        db, workspace_id, current_user,
        name=body.name, description=body.description,
    )
    return _to_workspace_response(ws)


@router.delete("/{workspace_id}")
async def delete_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await WorkspaceService.delete_workspace(db, workspace_id, current_user)
    return MessageResponse(detail="Deleted")
