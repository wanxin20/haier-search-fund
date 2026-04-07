"""MCP 服务管理 Schema — 请求/响应数据结构。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


# ── 请求 ──────────────────────────────────────────────────────

class McpServiceCreate(BaseModel):
    """创建 MCP 服务请求"""
    name: str = Field(..., max_length=128, description="展示名称")
    slug: str = Field(..., max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$", description="唯一标识")
    description: str | None = None
    type: str = Field("sse", description="连接类型: sse / stdio")
    url: str | None = Field(None, description="SSE 端点 URL")
    command: str | None = Field(None, max_length=256, description="stdio 启动命令")
    args: list[str] | None = Field(None, description="stdio 命令参数")
    headers: dict[str, str] | None = Field(None, description="HTTP 请求头")
    env: dict[str, str] | None = Field(None, description="环境变量")
    is_enabled: bool = True
    sort_order: int = 0


class McpServiceUpdate(BaseModel):
    """更新 MCP 服务请求（所有字段可选，slug 不可改）"""
    name: str | None = Field(None, max_length=128)
    description: str | None = None
    type: str | None = None
    url: str | None = None
    command: str | None = Field(None, max_length=256)
    args: list[str] | None = None
    headers: dict[str, str] | None = None
    env: dict[str, str] | None = None
    is_enabled: bool | None = None
    sort_order: int | None = None


# ── 响应 ──────────────────────────────────────────────────────

class McpServiceToolItem(BaseModel):
    """MCP 服务工具项"""
    id: str
    tool_name: str
    description: str | None = None
    input_schema: dict[str, Any] | None = None


class McpServiceResponse(BaseModel):
    """MCP 服务列表项"""
    id: str
    name: str
    slug: str
    description: str | None = None
    type: str
    url: str | None = None
    command: str | None = None
    args: list[str] | None = None
    headers: dict[str, str] | None = None
    env: dict[str, str] | None = None
    is_enabled: bool
    sort_order: int
    tool_count: int = 0
    created_at: str | None = None
    updated_at: str | None = None


class McpServiceDetailResponse(McpServiceResponse):
    """MCP 服务详情（含已发现工具列表）"""
    tools: list[McpServiceToolItem] = []


class McpServiceListResponse(BaseModel):
    """MCP 服务列表响应"""
    items: list[McpServiceResponse]
    total: int


class McpServiceDiscoverResponse(BaseModel):
    """工具发现响应"""
    discovered: int
    tools: list[McpServiceToolItem]


class McpServiceEnabledResponse(BaseModel):
    """已启用 MCP 服务配置（Claude Code settings.json 格式）"""
    mcpServers: dict[str, Any]
