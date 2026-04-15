"""Project CRUD routes with stage management and member management."""

from __future__ import annotations

import logging
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_permission
from apps.server.models.audit import AuditLog
from apps.server.utils.audit import add_audit_log
from apps.server.models.project import Project
from apps.server.models.user import User
from apps.server.services.project_service import ProjectService, ProjectMemberService
from apps.server.schemas.project import (
    ProjectCreate, ProjectUpdate, StageUpdate,
    ProjectResponse, ProjectListResponse,
    ProjectMemberResponse, ProjectMemberListResponse, AddProjectMemberRequest,
    TimelineEvent, TimelineEventDetail, TimelineResponse,
)
from apps.server.schemas.common import MessageResponse
from apps.server.dependencies.project_access import (
    _is_admin,
    require_project_access, require_project_owner_or_admin,
)

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _to_project_response(p: Project) -> ProjectResponse:
    return ProjectResponse(
        id=str(p.id),
        name=p.name,
        description=p.description,
        owner_id=str(p.owner_id) if p.owner_id else None,
        stage=p.stage,
        priority=p.priority,
        member_count=len(p.members) if p.members else 0,
        created_at=p.created_at.isoformat() if p.created_at else None,
        updated_at=p.updated_at.isoformat() if p.updated_at else None,
    )


# ── 项目 CRUD ────────────────────────────────────────────────


@router.get("")
async def list_projects(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    keyword: str | None = Query(None, description="关键字搜索：名称/描述"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectListResponse:
    """列出项目。admin 查看全部；其他用户查看自己是成员的项目。"""
    items, total = await ProjectService.list_projects(
        db, offset=offset, limit=limit, current_user=current_user, keyword=keyword
    )
    return ProjectListResponse(
        items=[_to_project_response(p) for p in items],
        total=total,
    )


@router.post("")
async def create_project(
    body: ProjectCreate,
    current_user: User = Depends(require_permission("project:write")),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    """创建项目。GROUP_LEADER / ADMIN / SUPER_ADMIN 可创建，创建者自动成为组长。"""
    p = await ProjectService.create_project(
        db, current_user.id, body.name, body.description
    )
    logger.info("创建项目: name=%s, by user=%s", body.name, current_user.username)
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
    """删除项目（仅项目组长或 admin）。"""
    await ProjectService.delete_project(db, project_id, current_user)
    logger.info("删除项目: project_id=%s, by user=%s", project_id, current_user.username)
    return MessageResponse(detail="已删除")


@router.put("/{project_id}/stage")
async def update_stage(
    project_id: UUID,
    body: StageUpdate,
    request: Request,
    current_user: User = Depends(require_project_access()),
    db: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    old_project = await ProjectService.get_project(db, project_id)
    old_stage = old_project.stage

    p = await ProjectService.change_stage(db, project_id, body.stage, current_user)
    logger.info("项目阶段变更: project_id=%s, %s → %s, by user=%s", project_id, old_stage, body.stage, current_user.username)

    add_audit_log(
        db, user_id=current_user.id, action="STAGE_CHANGE",
        resource_type="projects", resource_id=str(project_id),
        detail={"current": old_stage, "target": body.stage},
        request=request,
    )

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
            AuditLog.action == "STAGE_CHANGE",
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


# ── 项目成员管理 ──────────────────────────────────────────────


@router.get("/{project_id}/members")
async def list_members(
    project_id: UUID,
    _user: User = Depends(require_project_access()),
    db: AsyncSession = Depends(get_db),
) -> ProjectMemberListResponse:
    """列出项目所有成员。"""
    members = await ProjectMemberService.list_members(db, project_id)
    return ProjectMemberListResponse(
        items=[
            ProjectMemberResponse(
                user_id=str(m.user_id),
                username=m.user.username if m.user else "",
                display_name=m.user.display_name if m.user else None,
                role=m.role,
                joined_at=m.created_at.isoformat() if m.created_at else None,
            )
            for m in members
        ],
        total=len(members),
    )


@router.post("/{project_id}/members")
async def add_member(
    project_id: UUID,
    body: AddProjectMemberRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectMemberResponse:
    """添加项目成员（仅组长或管理员可操作）。"""
    member = await ProjectMemberService.add_member(
        db, project_id, UUID(body.user_id), current_user
    )
    # 重新查询以获取 user 关系
    from sqlalchemy.orm import selectinload
    from apps.server.models.project import ProjectMember
    result = await db.execute(
        select(ProjectMember)
        .options(selectinload(ProjectMember.user))
        .where(ProjectMember.id == member.id)
    )
    m = result.scalar_one()
    logger.info("添加项目成员: project_id=%s, user_id=%s, by user=%s", project_id, body.user_id, current_user.username)
    return ProjectMemberResponse(
        user_id=str(m.user_id),
        username=m.user.username if m.user else "",
        display_name=m.user.display_name if m.user else None,
        role=m.role,
        joined_at=m.created_at.isoformat() if m.created_at else None,
    )


@router.delete("/{project_id}/members/{user_id}")
async def remove_member(
    project_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """移除项目成员（仅组长或管理员可操作）。"""
    await ProjectMemberService.remove_member(db, project_id, user_id, current_user)
    logger.info("移除项目成员: project_id=%s, user_id=%s, by user=%s", project_id, user_id, current_user.username)
    return MessageResponse(detail="已移除成员")
