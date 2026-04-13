"""Workflow CRUD routes.

所有涉及 project_id 的接口均校验用户是否为该项目所属工作空间的成员。
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.models.workflow import Workflow
from apps.server.schemas.workflow import (
    WorkflowCreate, WorkflowUpdate,
    WorkflowResponse, WorkflowDetailResponse, WorkflowListResponse,
    TriggerConfig, WorkflowStep,
)
from apps.server.schemas.common import MessageResponse
from apps.server.services.workflow_service import WorkflowService
from apps.server.dependencies.project_access import check_project_access, require_project_access

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


def _to_workflow_response(wf: Workflow) -> WorkflowResponse:
    return WorkflowResponse(
        id=str(wf.id), project_id=str(wf.project_id), name=wf.name,
        description=wf.description, trigger_type=wf.trigger_type,
        status=wf.status, run_count=wf.run_count,
        last_run_at=wf.last_run_at,
        created_at=wf.created_at.isoformat() if wf.created_at else None,
        source_session_id=wf.source_session_id,
        source_project_id=str(wf.source_project_id) if wf.source_project_id else None,
    )


@router.get("")
async def list_workflows(
    project_id: UUID | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowListResponse:
    """列出工作流（指定 project_id 时校验工作空间成员身份）。"""
    if project_id:
        await check_project_access(db, project_id, current_user)
    items, total = await WorkflowService.list_workflows(db, project_id, offset, limit)
    return WorkflowListResponse(items=[_to_workflow_response(w) for w in items], total=total)


@router.post("")
async def create_workflow(
    body: WorkflowCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """创建工作流（需为该项目所属工作空间的成员）。"""
    await check_project_access(db, UUID(body.project_id), current_user)
    wf = await WorkflowService.create_workflow(
        db, UUID(body.project_id), body.name, body.description,
        body.trigger_type, body.trigger_config, body.steps,
        source_session_id=body.source_session_id,
        source_project_id=UUID(body.source_project_id) if body.source_project_id else None,
    )
    return _to_workflow_response(wf)


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowDetailResponse:
    """获取工作流详情（需为该工作流所属工作空间的成员）。"""
    wf = await WorkflowService.get_workflow(db, workflow_id)
    # 复用 _check_ownership，已扩展为工作空间成员校验
    await WorkflowService._check_ownership(db, wf, current_user)
    tc = TriggerConfig(**wf.trigger_config) if wf.trigger_config else None
    steps = [WorkflowStep(**s) for s in wf.steps] if wf.steps else None
    return WorkflowDetailResponse(
        id=str(wf.id), project_id=str(wf.project_id), name=wf.name,
        description=wf.description, trigger_type=wf.trigger_type,
        status=wf.status, run_count=wf.run_count,
        last_run_at=wf.last_run_at,
        created_at=wf.created_at.isoformat() if wf.created_at else None,
        source_session_id=wf.source_session_id,
        source_project_id=str(wf.source_project_id) if wf.source_project_id else None,
        trigger_config=tc, steps=steps,
    )


@router.put("/{workflow_id}")
async def update_workflow(
    workflow_id: UUID,
    body: WorkflowUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    wf = await WorkflowService.update_workflow(
        db, workflow_id, current_user,
        name=body.name, description=body.description,
        trigger_type=body.trigger_type, trigger_config=body.trigger_config,
        steps=body.steps, status=body.status,
    )
    return _to_workflow_response(wf)


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await WorkflowService.delete_workflow(db, workflow_id, current_user)
    return MessageResponse(detail="已删除")


@router.post("/{workflow_id}/run")
async def run_workflow(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """触发工作流（需为该工作流所属工作空间的成员）。"""
    wf = await WorkflowService.get_workflow(db, workflow_id)
    await WorkflowService._check_ownership(db, wf, current_user)
    wf = await WorkflowService.mark_run(db, workflow_id)
    return _to_workflow_response(wf)
