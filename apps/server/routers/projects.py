"""Project CRUD routes with stage management."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.models.enums import ProjectStage
from apps.server.services.project_service import ProjectService

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    workspace_id: UUID
    name: str
    description: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    stage: ProjectStage | None = None
    settings: dict | None = None


def _proj_dict(p) -> dict:
    return {
        "id": str(p.id),
        "name": p.name,
        "description": p.description,
        "workspace_id": str(p.workspace_id),
        "owner_id": str(p.owner_id),
        "stage": p.stage,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


@router.get("/")
async def list_projects(
    workspace_id: UUID = Query(...),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items, total = await ProjectService.list_projects(db, workspace_id, offset, limit)
    return {"items": [_proj_dict(p) for p in items], "total": total}


@router.post("/")
async def create_project(
    body: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    p = await ProjectService.create_project(
        db, body.workspace_id, current_user.id, body.name, body.description
    )
    return _proj_dict(p)


@router.get("/{project_id}")
async def get_project(
    project_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    p = await ProjectService.get_project(db, project_id)
    return _proj_dict(p)


@router.patch("/{project_id}")
async def update_project(
    project_id: UUID,
    body: ProjectUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    p = await ProjectService.update_project(db, project_id, **body.model_dump(exclude_none=True))
    return _proj_dict(p)


@router.delete("/{project_id}")
async def delete_project(
    project_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await ProjectService.delete_project(db, project_id)
    return {"detail": "Deleted"}
