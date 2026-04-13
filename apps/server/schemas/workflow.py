from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import TriggerType, WorkflowStatus


class TriggerConfig(BaseModel):
    cron: str | None = None
    event_type: str | None = None


class WorkflowStep(BaseModel):
    """工作流指令（"步骤"保留旧字段名以兼容 JSONB 存储）。

    新范式下每个 step 就是一条用户动作指令，按顺序重放。
    """
    id: str | None = None                # 指令唯一标识
    order: int = 0                       # 执行顺序
    content: str                         # 指令内容（可含 {{变量}}）
    note: str | None = None              # 备注
    requires_attachment: bool = False    # 是否依赖附件


class WorkflowResponse(BaseModel):
    id: str
    user_id: str | None
    user_name: str | None
    name: str
    description: str | None
    trigger_type: str
    status: str
    run_count: int
    last_run_at: str | None
    created_at: str | None
    source_session_id: str | None = None      # 来源对话 ID
    source_project_id: str | None = None      # 来源项目 ID


class WorkflowDetailResponse(WorkflowResponse):
    trigger_config: TriggerConfig | None
    steps: list[WorkflowStep] | None


class WorkflowCreate(BaseModel):
    name: str
    description: str | None = None
    trigger_type: TriggerType = TriggerType.MANUAL
    trigger_config: TriggerConfig | None = None
    steps: list[WorkflowStep] | None = None
    source_session_id: str | None = None
    source_project_id: str | None = None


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
