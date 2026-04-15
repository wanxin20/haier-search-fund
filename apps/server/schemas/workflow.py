from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import TriggerType, WorkflowStatus


class TriggerConfig(BaseModel):
    cron: str | None = None
    event_type: str | None = None


class WorkflowStep(BaseModel):
    """工作流指令（"步骤"保留旧字段名以兼容 JSONB 存储）。"""
    id: str | None = None                # 指令唯一标识
    order: int = 0                       # 执行顺序
    content: str                         # 指令内容（可含 {{变量}}）
    note: str | None = None              # 备注
    requires_attachment: bool = False    # 是否依赖附件


class WorkflowVariable(BaseModel):
    """工作流变量的元信息 —— 供运行前填表界面使用。

    可能来自两类场景：
    1. 实体替换（公司名、日期等）
    2. 对话中的用户决策/确认（"用 2024 年数据"、"改成柱状图"）
    """
    key: str                              # 对应指令中的 {{key}} 占位符
    question: str                         # 面向用户的提问文案，如"使用哪一年的数据？"
    default: str | None = None            # 原对话中用户选择的值，作为默认值预填
    hint: str | None = None               # 可选提示说明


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
    source_session_id: str | None = None
    source_project_id: str | None = None
    step_count: int = 0
    trigger_summary: str | None = None  # 如 cron 表达式或 event_type，供列表页直接展示


class WorkflowDetailResponse(WorkflowResponse):
    trigger_config: TriggerConfig | None
    steps: list[WorkflowStep] | None
    variables: list[WorkflowVariable] | None = None


class WorkflowCreate(BaseModel):
    name: str
    description: str | None = None
    trigger_type: TriggerType = TriggerType.MANUAL
    trigger_config: TriggerConfig | None = None
    steps: list[WorkflowStep] | None = None
    variables: list[WorkflowVariable] | None = None
    source_session_id: str | None = None
    source_project_id: str | None = None


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    trigger_type: TriggerType | None = None
    trigger_config: TriggerConfig | None = None
    steps: list[WorkflowStep] | None = None
    variables: list[WorkflowVariable] | None = None
    status: WorkflowStatus | None = None


class WorkflowListResponse(BaseModel):
    items: list[WorkflowResponse]
    total: int
