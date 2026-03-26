from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import TriggerType, WorkflowStatus


class TriggerConfig(BaseModel):
    cron: str | None = None
    event_type: str | None = None


class WorkflowStep(BaseModel):
    name: str
    action: str
    params: dict[str, str] | None = None  # Use str values only


class WorkflowResponse(BaseModel):
    id: str
    project_id: str
    name: str
    description: str | None
    trigger_type: str
    status: str
    run_count: int
    last_run_at: str | None
    created_at: str | None


class WorkflowDetailResponse(WorkflowResponse):
    trigger_config: TriggerConfig | None
    steps: list[WorkflowStep] | None


class WorkflowCreate(BaseModel):
    project_id: str
    name: str
    description: str | None = None
    trigger_type: TriggerType = TriggerType.MANUAL
    trigger_config: TriggerConfig | None = None
    steps: list[WorkflowStep] | None = None


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    trigger_type: TriggerType | None = None
    trigger_config: TriggerConfig | None = None
    steps: list[WorkflowStep] | None = None
    status: WorkflowStatus | None = None


class WorkflowListResponse(BaseModel):
    items: list[WorkflowResponse]
    total: int
