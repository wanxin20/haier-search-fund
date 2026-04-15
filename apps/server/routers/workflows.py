"""Workflow CRUD routes —— 列表所有人可见，编辑/删除仅创建者本人或 admin。"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.enums import TriggerType
from apps.server.models.user import User
from apps.server.models.workflow import Workflow
from apps.server.schemas.workflow import (
    WorkflowCreate, WorkflowUpdate,
    WorkflowResponse, WorkflowDetailResponse, WorkflowListResponse,
    TriggerConfig, WorkflowStep, WorkflowVariable,
)
from apps.server.schemas.common import MessageResponse
from apps.server.services.workflow_service import WorkflowService

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


def _summarize_trigger(trigger_type: str, trigger_config: dict | None) -> str | None:
    """将 trigger_config 压缩为列表页可直接展示的简短摘要。"""
    if not trigger_config:
        return None
    if trigger_type == TriggerType.SCHEDULE:
        return trigger_config.get("cron")
    if trigger_type == TriggerType.EVENT:
        return trigger_config.get("event_type")
    return None


def _to_workflow_response(wf: Workflow, user_name: str | None = None) -> WorkflowResponse:
    return WorkflowResponse(
        id=str(wf.id),
        user_id=str(wf.user_id) if wf.user_id else None,
        user_name=user_name,
        name=wf.name,
        description=wf.description, trigger_type=wf.trigger_type,
        status=wf.status, run_count=wf.run_count,
        last_run_at=wf.last_run_at,
        created_at=wf.created_at.isoformat() if wf.created_at else None,
        source_session_id=wf.source_session_id,
        source_project_id=str(wf.source_project_id) if wf.source_project_id else None,
        step_count=len(wf.steps) if wf.steps else 0,
        trigger_summary=_summarize_trigger(wf.trigger_type, wf.trigger_config),
    )


@router.get("")
async def list_workflows(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    keyword: str | None = Query(None, description="关键字搜索：名称/描述/创建人"),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowListResponse:
    """列出全部工作流（登录即可访问）。"""
    items, total = await WorkflowService.list_workflows(db, offset, limit, keyword=keyword)
    return WorkflowListResponse(
        items=[_to_workflow_response(wf, name) for wf, name in items],
        total=total,
    )


@router.post("")
async def create_workflow(
    body: WorkflowCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """创建工作流（登录即可创建，自动归属当前用户）。"""
    wf = await WorkflowService.create_workflow(
        db, current_user.id, body.name, body.description,
        body.trigger_type, body.trigger_config, body.steps,
        variables=body.variables,
        source_session_id=body.source_session_id,
        source_project_id=UUID(body.source_project_id) if body.source_project_id else None,
    )
    return _to_workflow_response(wf)


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowDetailResponse:
    """获取工作流详情。"""
    wf, user_name = await WorkflowService.get_workflow_with_user_name(db, workflow_id)
    tc = TriggerConfig(**wf.trigger_config) if wf.trigger_config else None
    steps = [WorkflowStep(**s) for s in wf.steps] if wf.steps else None
    variables = [WorkflowVariable(**v) for v in wf.variables] if wf.variables else None
    return WorkflowDetailResponse(
        id=str(wf.id),
        user_id=str(wf.user_id) if wf.user_id else None,
        user_name=user_name,
        name=wf.name,
        description=wf.description, trigger_type=wf.trigger_type,
        status=wf.status, run_count=wf.run_count,
        last_run_at=wf.last_run_at,
        created_at=wf.created_at.isoformat() if wf.created_at else None,
        source_session_id=wf.source_session_id,
        source_project_id=str(wf.source_project_id) if wf.source_project_id else None,
        trigger_config=tc, steps=steps, variables=variables,
    )


@router.put("/{workflow_id}")
async def update_workflow(
    workflow_id: UUID,
    body: WorkflowUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """更新工作流（仅创建者本人或 admin）。"""
    wf = await WorkflowService.update_workflow(
        db, workflow_id, current_user,
        name=body.name, description=body.description,
        trigger_type=body.trigger_type, trigger_config=body.trigger_config,
        steps=body.steps, variables=body.variables, status=body.status,
    )
    return _to_workflow_response(wf)


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除工作流（仅创建者本人或 admin）。"""
    await WorkflowService.delete_workflow(db, workflow_id, current_user)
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
