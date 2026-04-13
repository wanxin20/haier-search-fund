"""Workflow CRUD routes —— 工作流已与项目解耦，所有登录用户可访问。"""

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

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


def _to_workflow_response(wf: Workflow) -> WorkflowResponse:
    return WorkflowResponse(
        id=str(wf.id), name=wf.name,
        description=wf.description, trigger_type=wf.trigger_type,
        status=wf.status, run_count=wf.run_count,
        last_run_at=wf.last_run_at,
        created_at=wf.created_at.isoformat() if wf.created_at else None,
    )


@router.get("")
async def list_workflows(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowListResponse:
    """列出全部工作流（登录即可访问）。"""
    items, total = await WorkflowService.list_workflows(db, offset, limit)
    return WorkflowListResponse(items=[_to_workflow_response(w) for w in items], total=total)


@router.post("")
async def create_workflow(
    body: WorkflowCreate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """创建工作流（登录即可创建）。"""
    wf = await WorkflowService.create_workflow(
        db, body.name, body.description,
        body.trigger_type, body.trigger_config, body.steps,
    )
    return _to_workflow_response(wf)


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowDetailResponse:
    """获取工作流详情。"""
    wf = await WorkflowService.get_workflow(db, workflow_id)
    tc = TriggerConfig(**wf.trigger_config) if wf.trigger_config else None
    steps = [WorkflowStep(**s) for s in wf.steps] if wf.steps else None
    return WorkflowDetailResponse(
        id=str(wf.id), name=wf.name,
        description=wf.description, trigger_type=wf.trigger_type,
        status=wf.status, run_count=wf.run_count,
        last_run_at=wf.last_run_at,
        created_at=wf.created_at.isoformat() if wf.created_at else None,
        trigger_config=tc, steps=steps,
    )


@router.put("/{workflow_id}")
async def update_workflow(
    workflow_id: UUID,
    body: WorkflowUpdate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    wf = await WorkflowService.update_workflow(
        db, workflow_id,
        name=body.name, description=body.description,
        trigger_type=body.trigger_type, trigger_config=body.trigger_config,
        steps=body.steps, status=body.status,
    )
    return _to_workflow_response(wf)


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await WorkflowService.delete_workflow(db, workflow_id)
    return MessageResponse(detail="已删除")


@router.post("/{workflow_id}/run")
async def run_workflow(
    workflow_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """触发工作流。"""
    await WorkflowService.get_workflow(db, workflow_id)
    wf = await WorkflowService.mark_run(db, workflow_id)
    return _to_workflow_response(wf)
