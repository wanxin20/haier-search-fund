"""Project CRUD routes with stage management."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.models.project import Project
from apps.server.services.project_service import ProjectService
from apps.server.schemas.project import (
    ProjectCreate, ProjectUpdate, StageUpdate,
    ProjectResponse, ProjectListResponse,
    TimelineEvent, TimelineEventDetail, TimelineResponse,
)
from apps.server.schemas.common import MessageResponse

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _to_project_response(p: Project) -> ProjectResponse:
    return ProjectResponse(
        id=str(p.id),
        name=p.name,
        description=p.description,
        workspace_id=str(p.workspace_id),
        owner_id=str(p.owner_id) if p.owner_id else None,
        stage=p.stage,
        priority=p.priority,
        created_at=p.created_at.isoformat() if p.created_at else None,
        updated_at=p.updated_at.isoformat() if p.updated_at else None,
    )


@router.get("/")
async def list_projects(
    workspace_id: UUID | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectListResponse:
    items, total = await ProjectService.list_projects(
        db, workspace_id=workspace_id, offset=offset, limit=limit, current_user=current_user
    )
    return ProjectListResponse(
        items=[_to_project_response(p) for p in items],
        total=total,
    )


@router.post("/")
async def create_project(
    body: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    p = await ProjectService.create_project(
        db, body.workspace_id, current_user.id, body.name, body.description
    )
    return _to_project_response(p)


@router.get("/{project_id}")
async def get_project(
    project_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    p = await ProjectService.get_project(db, project_id)
    return _to_project_response(p)


@router.patch("/{project_id}")
async def update_project(
    project_id: UUID,
    body: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    p = await ProjectService.update_project(
        db, project_id, current_user,
        name=body.name, description=body.description,
        settings=body.settings, priority=body.priority,
    )
    return _to_project_response(p)


@router.delete("/{project_id}")
async def delete_project(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await ProjectService.delete_project(db, project_id, current_user)
    return MessageResponse(detail="Deleted")


@router.put("/{project_id}/stage")
async def update_stage(
    project_id: UUID,
    body: StageUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    p = await ProjectService.change_stage(db, project_id, body.stage, current_user)
    return _to_project_response(p)


@router.get("/{project_id}/timeline")
async def project_timeline(
    project_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TimelineResponse:
    """查询项目阶段变更历史（从审计日志中提取）"""
    from sqlalchemy import select
    from apps.server.models.audit import AuditLog

    result = await db.execute(
        select(AuditLog)
        .where(
            AuditLog.resource_type == "projects",
            AuditLog.resource_id == str(project_id),
        )
        .order_by(AuditLog.created_at.asc())
    )
    logs = result.scalars().all()
    return TimelineResponse(
        project_id=str(project_id),
        events=[
            TimelineEvent(
                action=log.action,
                detail=log.detail,
                created_at=log.created_at.isoformat() if log.created_at else None,
                user_id=str(log.user_id) if log.user_id else None,
            )
            for log in logs
        ],
    )
