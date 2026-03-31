"""Project CRUD routes with stage management."""

from __future__ import annotations

import logging
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import ForbiddenError
from apps.server.models.audit import AuditLog
from apps.server.models.project import Project
from apps.server.models.user import User
from apps.server.services.project_service import ProjectService
from apps.server.schemas.project import (
    ProjectCreate, ProjectUpdate, StageUpdate,
    ProjectResponse, ProjectListResponse,
    TimelineEvent, TimelineEventDetail, TimelineResponse,
)
from apps.server.schemas.common import MessageResponse
from apps.server.dependencies.project_access import (
    _is_admin, _is_workspace_member, _is_workspace_owner,
    require_project_access,
)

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


@router.get("")
async def list_projects(
    workspace_id: UUID | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectListResponse:
    """列出项目。

    - 传 workspace_id：返回该工作空间下所有项目（需为成员）
    - 不传：返回用户所有所在工作空间的项目（admin 返回全部）
    """
    if workspace_id and not _is_admin(current_user):
        if not await _is_workspace_member(db, workspace_id, current_user.id):
            raise ForbiddenError(code="NOT_WORKSPACE_MEMBER", message="您不是该工作空间的成员")

    items, total = await ProjectService.list_projects(
        db, workspace_id=workspace_id, offset=offset, limit=limit, current_user=current_user
    )
    return ProjectListResponse(
        items=[_to_project_response(p) for p in items],
        total=total,
    )


@router.post("")
async def create_project(
    body: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    """创建项目。仅 workspace owner（组长）或 admin 可创建。"""
    if not _is_admin(current_user) and not await _is_workspace_owner(db, body.workspace_id, current_user.id):
        raise ForbiddenError(
            code="NOT_WORKSPACE_OWNER",
            message="仅工作空间创建者（组长）或管理员可在该工作空间下创建项目",
        )
    p = await ProjectService.create_project(
        db, body.workspace_id, current_user.id, body.name, body.description
    )
    logger.info("创建项目: name=%s, workspace_id=%s, by user=%s", body.name, body.workspace_id, current_user.username)
    return _to_project_response(p)


@router.get("/{project_id}")
async def get_project(
    project_id: UUID,
    current_user: User = Depends(require_project_access()),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    p = await ProjectService.get_project(db, project_id)
    return _to_project_response(p)


@router.patch("/{project_id}")
async def update_project(
    project_id: UUID,
    body: ProjectUpdate,
    current_user: User = Depends(require_project_access()),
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
    current_user: User = Depends(require_project_access()),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除项目（仅 workspace owner 或 admin）。"""
    await ProjectService.delete_project(db, project_id, current_user)
    logger.info("删除项目: project_id=%s, by user=%s", project_id, current_user.username)
    return MessageResponse(detail="已删除")


@router.put("/{project_id}/stage")
async def update_stage(
    project_id: UUID,
    body: StageUpdate,
    current_user: User = Depends(require_project_access()),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    # 先记录旧阶段
    old_project = await ProjectService.get_project(db, project_id)
    old_stage = old_project.stage

    p = await ProjectService.change_stage(db, project_id, body.stage, current_user)
    logger.info("项目阶段变更: project_id=%s, %s → %s, by user=%s", project_id, old_stage, body.stage, current_user.username)

    # 写入阶段变更审计日志（带 current/target 详情）
    audit = AuditLog(
        user_id=current_user.id,
        action="stage_change",
        resource_type="projects",
        resource_id=str(project_id),
        detail={"current": old_stage, "target": body.stage},
    )
    db.add(audit)
    await db.flush()

    return _to_project_response(p)


@router.get("/{project_id}/timeline")
async def project_timeline(
    project_id: UUID,
    _user: User = Depends(require_project_access()),
    db: AsyncSession = Depends(get_db),
) -> TimelineResponse:
    """查询项目阶段变更历史（从审计日志中提取）。"""
    result = await db.execute(
        select(AuditLog)
        .where(
            AuditLog.resource_type == "projects",
            AuditLog.resource_id == str(project_id),
            AuditLog.action == "stage_change",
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
