"""Workflow CRUD routes."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.models.enums import TriggerType, WorkflowStatus
from apps.server.services.workflow_service import WorkflowService

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


class WorkflowCreate(BaseModel):
    project_id: UUID
    name: str
    description: str | None = None
    trigger_type: TriggerType = TriggerType.MANUAL
    trigger_config: dict | None = None
    steps: dict | None = None


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    trigger_type: TriggerType | None = None
    trigger_config: dict | None = None
    steps: dict | None = None
    status: WorkflowStatus | None = None


def _wf_dict(wf) -> dict:
    return {
        "id": str(wf.id),
        "project_id": str(wf.project_id),
        "name": wf.name,
        "description": wf.description,
        "trigger_type": wf.trigger_type,
        "status": wf.status,
        "run_count": wf.run_count,
        "last_run_at": wf.last_run_at,
        "created_at": wf.created_at.isoformat() if wf.created_at else None,
    }


@router.get("/")
async def list_workflows(
    project_id: UUID | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items, total = await WorkflowService.list_workflows(db, project_id, offset, limit)
    return {"items": [_wf_dict(w) for w in items], "total": total}


@router.post("/")
async def create_workflow(
    body: WorkflowCreate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    wf = await WorkflowService.create_workflow(
        db, body.project_id, body.name, body.description,
        body.trigger_type, body.trigger_config, body.steps,
    )
    return _wf_dict(wf)


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    wf = await WorkflowService.get_workflow(db, workflow_id)
    d = _wf_dict(wf)
    d["trigger_config"] = wf.trigger_config
    d["steps"] = wf.steps
    return d


@router.put("/{workflow_id}")
async def update_workflow(
    workflow_id: UUID,
    body: WorkflowUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    wf = await WorkflowService.update_workflow(
        db, workflow_id, current_user, **body.model_dump(exclude_none=True)
    )
    return _wf_dict(wf)


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await WorkflowService.delete_workflow(db, workflow_id, current_user)
    return {"detail": "Deleted"}


@router.post("/{workflow_id}/run")
async def run_workflow(
    workflow_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark workflow as having been triggered (actual execution is handled externally)."""
    wf = await WorkflowService.mark_run(db, workflow_id)
    return _wf_dict(wf)
