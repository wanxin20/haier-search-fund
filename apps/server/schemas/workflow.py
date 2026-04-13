from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import TriggerType, WorkflowStatus


class TriggerConfig(BaseModel):
    cron: str | None = None
    event_type: str | None = None


class WorkflowStep(BaseModel):
    id: str | None = None                  # 节点唯一标识（前端生成 UUID，后端创建时自动补全）
    name: str
    action: str
    params: dict[str, str] | None = None  # Use str values only
    # ── 节点级 Agent 配置（工作流编排用） ──
    system_prompt: str | None = None       # 节点 system prompt
    model: str | None = None               # 模型，默认继承全局
    tools: list[str] | None = None         # 工具白名单（高级配置）
    mcp_servers: list[str] | None = None   # MCP 服务器列表（高级配置）
    skills: list[str] | None = None        # 技能列表（高级配置）
    max_turns: int | None = None           # 最大推理轮次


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


class WorkflowDetailResponse(WorkflowResponse):
    trigger_config: TriggerConfig | None
    steps: list[WorkflowStep] | None


class WorkflowCreate(BaseModel):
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
