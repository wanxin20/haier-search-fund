"""MCP 服务管理模型 — 外部 MCP 服务注册与工具发现。"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from apps.server.models.base import Base, TimestampMixin, UUIDMixin


class McpService(UUIDMixin, TimestampMixin, Base):
    """MCP 服务注册表 — 管理所有外部 MCP 服务的连接配置。"""

    __tablename__ = "mcp_services"

    name: Mapped[str] = mapped_column(String(128), comment="展示名称")
    slug: Mapped[str] = mapped_column(String(64), unique=True, comment="唯一标识")
    description: Mapped[str | None] = mapped_column(Text, comment="服务描述")
    type: Mapped[str] = mapped_column(String(20), server_default="sse", comment="连接类型: sse / stdio")
    url: Mapped[str | None] = mapped_column(Text, comment="SSE 端点 URL")
    command: Mapped[str | None] = mapped_column(String(256), comment="stdio 启动命令")
    args: Mapped[list[str] | None] = mapped_column(JSONB, comment="stdio 命令参数")
    headers: Mapped[dict[str, str] | None] = mapped_column(JSONB, comment="HTTP 请求头")
    env: Mapped[dict[str, str] | None] = mapped_column(JSONB, comment="环境变量")
    is_enabled: Mapped[bool] = mapped_column(Boolean, server_default="true", comment="是否启用")
    sort_order: Mapped[int] = mapped_column(Integer, server_default="0", comment="排序权重")

    # ── 关联 ──────────────────────────────────────────────────
    tools: Mapped[list[McpServiceTool]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class McpServiceTool(UUIDMixin, TimestampMixin, Base):
    """MCP 服务工具表 — 通过 discover 发现并持久化的工具。"""

    __tablename__ = "mcp_service_tools"

    service_id: Mapped[UUID] = mapped_column(
        ForeignKey("mcp_services.id", ondelete="CASCADE"), comment="所属 MCP 服务"
    )
    tool_name: Mapped[str] = mapped_column(String(128), comment="工具名称")
    description: Mapped[str | None] = mapped_column(Text, comment="工具描述")
    input_schema: Mapped[dict[str, Any] | None] = mapped_column(JSONB, comment="入参 JSON Schema")

    # ── 关联 ──────────────────────────────────────────────────
    service: Mapped[McpService] = relationship(back_populates="tools")
