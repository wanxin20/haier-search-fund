# MCP 服务管理 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 MCP 服务的后台管理（CRUD + 工具发现）和 Admin 前端管理页面，排除客户端集成部分。

**Architecture:** 后端新增 `mcp_services` 和 `mcp_service_tools` 两张表，提供 RESTful API；Admin 前端新增一级菜单页面，支持 MCP 服务的增删改查、启用/禁用切换和工具发现功能。

**Tech Stack:** Python 3.11+ / FastAPI / SQLAlchemy 2.0 / PostgreSQL（后端）；React 18 / TypeScript / Ant Design 5 / Vite（前端）

**Spec:** `架构文档/07-MCP服务管理设计方案.md`

---

## Task 1: 数据库迁移脚本

**Files:**
- Create: `apps/server/db/migrations/011_mcp_services.sql`

- [ ] **Step 1: 编写迁移脚本**

```sql
-- ============================================================
-- 011_mcp_services.sql
-- MCP 服务管理 — 服务注册 + 工具发现
-- ============================================================

-- 1. MCP 服务主表
CREATE TABLE IF NOT EXISTS mcp_services (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    slug        VARCHAR(64)  NOT NULL UNIQUE,
    description TEXT,
    type        VARCHAR(20)  NOT NULL DEFAULT 'sse',
    url         TEXT,
    command     VARCHAR(256),
    args        JSONB,
    headers     JSONB,
    env         JSONB,
    is_enabled  BOOLEAN NOT NULL DEFAULT true,
    sort_order  INT     NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE mcp_services IS 'MCP 服务注册表 — 管理所有外部 MCP 服务的连接配置';
COMMENT ON COLUMN mcp_services.slug IS '唯一标识，直接用作 Claude Code settings.json 中 mcpServers 的 key';
COMMENT ON COLUMN mcp_services.type IS '连接类型: sse（HTTP SSE）或 stdio（子进程标准输入输出）';

-- 2. MCP 服务工具表
CREATE TABLE IF NOT EXISTS mcp_service_tools (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service_id   UUID NOT NULL REFERENCES mcp_services(id) ON DELETE CASCADE,
    tool_name    VARCHAR(128) NOT NULL,
    description  TEXT,
    input_schema JSONB,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(service_id, tool_name)
);

CREATE INDEX IF NOT EXISTS idx_mcp_service_tools_service_id
    ON mcp_service_tools(service_id);

COMMENT ON TABLE mcp_service_tools IS 'MCP 服务工具表 — 通过 discover 发现并持久化的工具列表';

-- ============================================================
-- 验证
-- ============================================================
-- SELECT table_name FROM information_schema.tables
--   WHERE table_name IN ('mcp_services', 'mcp_service_tools');
```

- [ ] **Step 2: Commit**

```bash
git add apps/server/db/migrations/011_mcp_services.sql
git commit -m "feat(db): add mcp_services and mcp_service_tools tables migration"
```

---

## Task 2: 后端枚举 + ORM 模型

**Files:**
- Modify: `apps/server/models/enums.py` (末尾追加)
- Create: `apps/server/models/mcp_service.py`
- Modify: `apps/server/models/__init__.py`

- [ ] **Step 1: 在 enums.py 末尾追加 McpServiceType**

在 `apps/server/models/enums.py` 文件末尾（`SkillFileType` 之后）追加：

```python
# ── MCP 服务相关 ──────────────────────────────────────────────

class McpServiceType(StrEnum):
    """MCP 服务连接类型"""
    SSE = "sse"      # HTTP Server-Sent Events
    STDIO = "stdio"  # 子进程标准输入输出
```

- [ ] **Step 2: 创建 mcp_service.py 模型文件**

创建 `apps/server/models/mcp_service.py`：

```python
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
```

- [ ] **Step 3: 更新 models/__init__.py**

在 `apps/server/models/__init__.py` 中：

1. 在 `from .enums import (...)` 中追加 `McpServiceType`
2. 在末尾（`from .async_task` 之后）追加：
   ```python
   from .mcp_service import McpService, McpServiceTool
   ```
3. 在 `__all__` 列表末尾追加：`"McpServiceType"`, `"McpService"`, `"McpServiceTool"`

- [ ] **Step 4: Commit**

```bash
git add apps/server/models/enums.py apps/server/models/mcp_service.py apps/server/models/__init__.py
git commit -m "feat(models): add McpService and McpServiceTool ORM models"
```

---

## Task 3: 后端 Pydantic Schema

**Files:**
- Create: `apps/server/schemas/mcp_service.py`

- [ ] **Step 1: 创建 Schema 文件**

创建 `apps/server/schemas/mcp_service.py`：

```python
"""MCP 服务管理 Schema — 请求/响应数据结构。"""
from __future__ import annotations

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
    input_schema: dict | None = None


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
    mcpServers: dict
```

- [ ] **Step 2: Commit**

```bash
git add apps/server/schemas/mcp_service.py
git commit -m "feat(schemas): add MCP service request/response schemas"
```

---

## Task 4: 后端 Service 层

**Files:**
- Create: `apps/server/services/mcp_service_service.py`

**Reference:**
- `apps/server/services/skill_service.py` — Service 层风格参考
- `apps/server/middleware/errors.py` — 自定义异常类

- [ ] **Step 1: 创建 Service 文件**

创建 `apps/server/services/mcp_service_service.py`：

```python
"""MCP 服务管理 — CRUD + 工具发现。"""
from __future__ import annotations

import logging
import re
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import BusinessError, ConflictError, NotFoundError
from apps.server.models.mcp_service import McpService, McpServiceTool

logger = logging.getLogger(__name__)

_SLUG_PATTERN: re.Pattern[str] = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class McpServiceService:
    """MCP 服务管理。"""

    # ── 查询 ──────────────────────────────────────────────────

    @staticmethod
    async def list_services(
        db: AsyncSession, *, is_enabled: bool | None = None
    ) -> tuple[list[dict[str, Any]], int]:
        """列表查询，附带 tool_count。返回 (items, total)。"""
        # 构建基础查询
        stmt = select(McpService).order_by(McpService.sort_order, McpService.created_at.desc())
        count_stmt = select(func.count(McpService.id))

        if is_enabled is not None:
            stmt = stmt.where(McpService.is_enabled == is_enabled)
            count_stmt = count_stmt.where(McpService.is_enabled == is_enabled)

        result = await db.execute(stmt)
        services = result.scalars().all()

        count_result = await db.execute(count_stmt)
        total = count_result.scalar() or 0

        items: list[dict[str, Any]] = []
        for svc in services:
            items.append({
                "id": str(svc.id),
                "name": svc.name,
                "slug": svc.slug,
                "description": svc.description,
                "type": svc.type,
                "url": svc.url,
                "command": svc.command,
                "args": svc.args,
                "headers": svc.headers,
                "env": svc.env,
                "is_enabled": svc.is_enabled,
                "sort_order": svc.sort_order,
                "tool_count": len(svc.tools) if svc.tools else 0,
                "created_at": svc.created_at.isoformat() if svc.created_at else None,
                "updated_at": svc.updated_at.isoformat() if svc.updated_at else None,
            })

        return items, total

    @staticmethod
    async def get_service(db: AsyncSession, service_id: UUID) -> McpService:
        """获取详情，含关联 tools。"""
        result = await db.execute(select(McpService).where(McpService.id == service_id))
        svc = result.scalar_one_or_none()
        if svc is None:
            raise NotFoundError("MCP 服务不存在")
        return svc

    # ── 写入 ──────────────────────────────────────────────────

    @staticmethod
    async def create_service(db: AsyncSession, **kwargs: Any) -> McpService:
        """创建服务。校验 slug 格式和唯一性。"""
        slug = kwargs.get("slug", "")
        if not _SLUG_PATTERN.match(slug):
            raise BusinessError(
                code="INVALID_SLUG",
                message="slug 只允许小写字母、数字和连字符，且不能以连字符开头",
            )

        # 唯一性校验
        exists = await db.execute(select(McpService.id).where(McpService.slug == slug))
        if exists.scalar_one_or_none() is not None:
            raise ConflictError(f"slug「{slug}」已被使用")

        # SSE 类型必须提供 url
        svc_type = kwargs.get("type", "sse")
        if svc_type == "sse" and not kwargs.get("url"):
            raise BusinessError(code="MISSING_URL", message="SSE 类型必须提供端点 URL")
        if svc_type == "stdio" and not kwargs.get("command"):
            raise BusinessError(code="MISSING_COMMAND", message="STDIO 类型必须提供启动命令")

        svc = McpService(**kwargs)
        db.add(svc)
        await db.flush()
        return svc

    @staticmethod
    async def update_service(db: AsyncSession, service_id: UUID, **kwargs: Any) -> McpService:
        """更新服务。slug 不可修改。"""
        svc = await McpServiceService.get_service(db, service_id)

        for field, value in kwargs.items():
            if value is not None:
                setattr(svc, field, value)

        # 类型变更后校验
        if svc.type == "sse" and not svc.url:
            raise BusinessError(code="MISSING_URL", message="SSE 类型必须提供端点 URL")
        if svc.type == "stdio" and not svc.command:
            raise BusinessError(code="MISSING_COMMAND", message="STDIO 类型必须提供启动命令")

        await db.flush()
        return svc

    @staticmethod
    async def delete_service(db: AsyncSession, service_id: UUID) -> None:
        """删除服务（级联删除 tools）。"""
        svc = await McpServiceService.get_service(db, service_id)
        await db.delete(svc)
        await db.flush()

    # ── 工具发现 ──────────────────────────────────────────────

    @staticmethod
    async def discover_tools(db: AsyncSession, service_id: UUID) -> list[McpServiceTool]:
        """连接 MCP 服务，调用 tools/list，全量替换工具记录。

        当前仅支持 SSE 类型的工具发现。
        流程：
        1. 连接 MCP SSE 端点，获取 session URL
        2. 发送 initialize 请求完成握手
        3. 发送 tools/list 请求获取工具列表
        4. 事务内：DELETE 旧工具 → INSERT 新工具
        """
        svc = await McpServiceService.get_service(db, service_id)

        if svc.type != "sse":
            raise BusinessError(
                code="UNSUPPORTED_DISCOVER",
                message="当前仅支持 SSE 类型 MCP 服务的工具发现",
            )

        tools_data = await _discover_sse_tools(svc)

        # 全量替换
        await db.execute(
            delete(McpServiceTool).where(McpServiceTool.service_id == service_id)
        )

        new_tools: list[McpServiceTool] = []
        for t in tools_data:
            tool = McpServiceTool(
                service_id=service_id,
                tool_name=t.get("name", ""),
                description=t.get("description"),
                input_schema=t.get("inputSchema"),
            )
            db.add(tool)
            new_tools.append(tool)

        await db.flush()
        return new_tools

    # ── 已启用服务配置 ────────────────────────────────────────

    @staticmethod
    async def get_enabled_settings(db: AsyncSession) -> dict[str, Any]:
        """获取所有已启用服务，输出 Claude Code settings.json mcpServers 格式。"""
        result = await db.execute(
            select(McpService)
            .where(McpService.is_enabled.is_(True))
            .order_by(McpService.sort_order)
        )
        services = result.scalars().all()

        mcp_servers: dict[str, Any] = {}
        for svc in services:
            config: dict[str, Any] = {"type": svc.type}
            if svc.type == "sse":
                config["url"] = svc.url
                if svc.headers:
                    config["headers"] = svc.headers
            elif svc.type == "stdio":
                config["command"] = svc.command
                if svc.args:
                    config["args"] = svc.args
                if svc.env:
                    config["env"] = svc.env
            mcp_servers[svc.slug] = config

        return {"mcpServers": mcp_servers}


# ── 内部函数：SSE MCP 工具发现 ────────────────────────────────


async def _discover_sse_tools(svc: McpService) -> list[dict[str, Any]]:
    """连接 SSE 类型的 MCP 服务，完成握手并获取工具列表。

    MCP 协议流程（Streamable HTTP transport）：
    1. GET /sse → 接收 endpoint 事件（包含 session message URL）
    2. POST 到 session URL → 发送 initialize 请求
    3. POST 到 session URL → 发送 tools/list 请求
    4. 解析响应中的 tools 数组
    """
    import json

    base_url = svc.url
    if not base_url:
        raise BusinessError(code="MISSING_URL", message="SSE 端点 URL 为空")

    request_headers: dict[str, str] = {}
    if svc.headers:
        request_headers.update(svc.headers)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Step 1: 连接 SSE 端点获取 session message URL
        message_url = await _get_sse_message_url(client, base_url, request_headers)

        # Step 2: 发送 initialize 请求
        init_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "haier-admin", "version": "1.0.0"},
            },
        }
        await _post_json_rpc(client, message_url, init_payload, request_headers)

        # Step 3: 发送 initialized 通知
        initialized_payload = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
        }
        await _post_json_rpc(client, message_url, initialized_payload, request_headers)

        # Step 4: 发送 tools/list 请求
        tools_payload = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        }
        tools_response = await _post_json_rpc(client, message_url, tools_payload, request_headers)

    # 解析工具列表
    if tools_response and "result" in tools_response:
        return tools_response["result"].get("tools", [])

    return []


async def _get_sse_message_url(
    client: httpx.AsyncClient, sse_url: str, headers: dict[str, str]
) -> str:
    """连接 SSE 端点，解析 endpoint 事件获取 message URL。"""
    import urllib.parse

    async with client.stream("GET", sse_url, headers=headers) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            # SSE 格式: "event: endpoint\ndata: /message?sessionId=xxx"
            if line.startswith("data:"):
                data = line[len("data:"):].strip()
                if data.startswith("/") or data.startswith("http"):
                    # 相对路径转绝对路径
                    if data.startswith("/"):
                        parsed = urllib.parse.urlparse(sse_url)
                        return f"{parsed.scheme}://{parsed.netloc}{data}"
                    return data

    raise BusinessError(code="SSE_CONNECT_FAILED", message="无法从 SSE 端点获取 session URL")


async def _post_json_rpc(
    client: httpx.AsyncClient,
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
) -> dict[str, Any] | None:
    """发送 JSON-RPC 请求，返回解析后的响应。通知类请求（无 id）返回 None。"""
    import json

    send_headers = {**headers, "Content-Type": "application/json"}
    resp = await client.post(url, json=payload, headers=send_headers)
    resp.raise_for_status()

    # 通知类请求无需响应
    if "id" not in payload:
        return None

    content_type = resp.headers.get("content-type", "")

    # 部分 MCP 服务以 SSE 返回响应
    if "text/event-stream" in content_type:
        for line in resp.text.splitlines():
            if line.startswith("data:"):
                data = line[len("data:"):].strip()
                if data:
                    return json.loads(data)
        return None

    # 标准 JSON 响应
    return resp.json()
```

- [ ] **Step 2: Commit**

```bash
git add apps/server/services/mcp_service_service.py
git commit -m "feat(services): add McpServiceService with CRUD and tool discovery"
```

---

## Task 5: 后端 Router 层

**Files:**
- Create: `apps/server/routers/mcp_services.py`
- Modify: `apps/server/routers/__init__.py`
- Modify: `apps/server/main.py`

**Reference:**
- `apps/server/routers/skills.py` — 路由风格参考
- `apps/server/middleware/auth.py:64` — `get_current_user` 依赖
- `apps/server/middleware/rbac.py:59` — `require_role` 依赖

- [ ] **Step 1: 创建路由文件**

创建 `apps/server/routers/mcp_services.py`：

```python
"""MCP 服务管理路由 — CRUD + 工具发现 + 已启用服务配置输出。"""
from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_role
from apps.server.models.enums import McpServiceType, UserRole
from apps.server.models.user import User
from apps.server.schemas.mcp_service import (
    McpServiceCreate,
    McpServiceDetailResponse,
    McpServiceDiscoverResponse,
    McpServiceEnabledResponse,
    McpServiceListResponse,
    McpServiceResponse,
    McpServiceToolItem,
    McpServiceUpdate,
)
from apps.server.services.mcp_service_service import McpServiceService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/mcp-services", tags=["MCP 服务管理"])


# ── 辅助转换 ──────────────────────────────────────────────────

def _to_response(item: dict) -> McpServiceResponse:
    """dict → McpServiceResponse"""
    return McpServiceResponse(**item)


def _to_detail_response(svc) -> McpServiceDetailResponse:
    """ORM → McpServiceDetailResponse"""
    return McpServiceDetailResponse(
        id=str(svc.id),
        name=svc.name,
        slug=svc.slug,
        description=svc.description,
        type=svc.type,
        url=svc.url,
        command=svc.command,
        args=svc.args,
        headers=svc.headers,
        env=svc.env,
        is_enabled=svc.is_enabled,
        sort_order=svc.sort_order,
        tool_count=len(svc.tools) if svc.tools else 0,
        created_at=svc.created_at.isoformat() if svc.created_at else None,
        updated_at=svc.updated_at.isoformat() if svc.updated_at else None,
        tools=[
            McpServiceToolItem(
                id=str(t.id),
                tool_name=t.tool_name,
                description=t.description,
                input_schema=t.input_schema,
            )
            for t in (svc.tools or [])
        ],
    )


def _to_tool_item(tool) -> McpServiceToolItem:
    """ORM → McpServiceToolItem"""
    return McpServiceToolItem(
        id=str(tool.id),
        tool_name=tool.tool_name,
        description=tool.description,
        input_schema=tool.input_schema,
    )


# ── 公开端点（登录用户） ──────────────────────────────────────

@router.get("/enabled", response_model=McpServiceEnabledResponse)
async def get_enabled_services(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpServiceEnabledResponse:
    """获取所有已启用 MCP 服务配置（Claude Code settings.json 格式）。"""
    data = await McpServiceService.get_enabled_settings(db)
    return McpServiceEnabledResponse(**data)


# ── 管理端点（仅 ADMIN / SUPER_ADMIN） ───────────────────────

@router.get("", response_model=McpServiceListResponse)
async def list_services(
    is_enabled: bool | None = Query(None, description="按启用状态过滤"),
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceListResponse:
    """列出 MCP 服务（含 tool_count）。"""
    items, total = await McpServiceService.list_services(db, is_enabled=is_enabled)
    return McpServiceListResponse(items=[_to_response(i) for i in items], total=total)


@router.get("/{service_id}", response_model=McpServiceDetailResponse)
async def get_service(
    service_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceDetailResponse:
    """获取 MCP 服务详情（含已发现工具列表）。"""
    svc = await McpServiceService.get_service(db, service_id)
    return _to_detail_response(svc)


@router.post("", response_model=McpServiceDetailResponse, status_code=201)
async def create_service(
    body: McpServiceCreate,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceDetailResponse:
    """创建 MCP 服务。"""
    svc = await McpServiceService.create_service(db, **body.model_dump())
    return _to_detail_response(svc)


@router.patch("/{service_id}", response_model=McpServiceDetailResponse)
async def update_service(
    service_id: UUID,
    body: McpServiceUpdate,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceDetailResponse:
    """更新 MCP 服务。"""
    svc = await McpServiceService.update_service(
        db, service_id, **body.model_dump(exclude_unset=True)
    )
    return _to_detail_response(svc)


@router.delete("/{service_id}", status_code=204)
async def delete_service(
    service_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> None:
    """删除 MCP 服务（级联删除已发现工具）。"""
    await McpServiceService.delete_service(db, service_id)


@router.post("/{service_id}/discover", response_model=McpServiceDiscoverResponse)
async def discover_tools(
    service_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceDiscoverResponse:
    """连接 MCP 服务，发现并存储工具列表。"""
    tools = await McpServiceService.discover_tools(db, service_id)
    return McpServiceDiscoverResponse(
        discovered=len(tools),
        tools=[_to_tool_item(t) for t in tools],
    )


@router.get("/{service_id}/tools", response_model=list[McpServiceToolItem])
async def list_tools(
    service_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[McpServiceToolItem]:
    """查看已发现的工具列表。"""
    svc = await McpServiceService.get_service(db, service_id)
    return [_to_tool_item(t) for t in (svc.tools or [])]
```

- [ ] **Step 2: 更新 routers/__init__.py**

在 `apps/server/routers/__init__.py` 中：

1. 在 `from . import (...)` 中追加 `mcp_services,`
2. 在 `__all__` 列表中追加 `"mcp_services"`

- [ ] **Step 3: 更新 main.py 挂载路由**

在 `apps/server/main.py` 中：

1. 在 import 块中追加 `mcp_services,`（在 `from apps.server.routers import (...)` 内）
2. 在路由挂载区域追加 `app.include_router(mcp_services.router)`

- [ ] **Step 4: Commit**

```bash
git add apps/server/routers/mcp_services.py apps/server/routers/__init__.py apps/server/main.py
git commit -m "feat(api): add MCP services CRUD + discover + enabled endpoints"
```

---

## Task 6: 前端 TypeScript 类型定义

**Files:**
- Create: `apps/admin/src/types/mcpService.ts`

- [ ] **Step 1: 创建类型文件**

创建 `apps/admin/src/types/mcpService.ts`：

```typescript
/** MCP 服务工具项 */
export interface McpServiceToolItem {
  id: string;
  tool_name: string;
  description: string | null;
  input_schema: Record<string, unknown> | null;
}

/** MCP 服务列表项 */
export interface McpServiceRecord {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  type: string;
  url: string | null;
  command: string | null;
  args: string[] | null;
  headers: Record<string, string> | null;
  env: Record<string, string> | null;
  is_enabled: boolean;
  sort_order: number;
  tool_count: number;
  created_at: string | null;
  updated_at: string | null;
}

/** MCP 服务详情（含工具列表） */
export interface McpServiceDetailRecord extends McpServiceRecord {
  tools: McpServiceToolItem[];
}

/** 创建 MCP 服务请求 */
export interface McpServiceCreateRequest {
  name: string;
  slug: string;
  description?: string;
  type: string;
  url?: string;
  command?: string;
  args?: string[];
  headers?: Record<string, string>;
  env?: Record<string, string>;
  is_enabled?: boolean;
  sort_order?: number;
}

/** 更新 MCP 服务请求 */
export interface McpServiceUpdateRequest {
  name?: string;
  description?: string;
  type?: string;
  url?: string;
  command?: string;
  args?: string[];
  headers?: Record<string, string>;
  env?: Record<string, string>;
  is_enabled?: boolean;
  sort_order?: number;
}

/** 工具发现响应 */
export interface McpServiceDiscoverResponse {
  discovered: number;
  tools: McpServiceToolItem[];
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/admin/src/types/mcpService.ts
git commit -m "feat(admin): add MCP service TypeScript type definitions"
```

---

## Task 7: 前端 API 服务层

**Files:**
- Create: `apps/admin/src/services/mcpServices.ts`

**Reference:**
- `apps/admin/src/services/skills.ts` — API 封装风格参考
- `apps/admin/src/services/api.ts` — axios 实例

- [ ] **Step 1: 创建 API 服务文件**

创建 `apps/admin/src/services/mcpServices.ts`：

```typescript
import type { AxiosResponse } from "axios";
import api from "./api";
import type {
  McpServiceRecord,
  McpServiceDetailRecord,
  McpServiceCreateRequest,
  McpServiceUpdateRequest,
  McpServiceDiscoverResponse,
  McpServiceToolItem,
} from "../types/mcpService";

/** 列出 MCP 服务 */
export function listMcpServices(params?: {
  is_enabled?: boolean;
}): Promise<AxiosResponse<{ items: McpServiceRecord[]; total: number }>> {
  return api.get("/mcp-services", { params });
}

/** 获取 MCP 服务详情 */
export function getMcpService(
  id: string,
): Promise<AxiosResponse<McpServiceDetailRecord>> {
  return api.get(`/mcp-services/${id}`);
}

/** 创建 MCP 服务 */
export function createMcpService(
  data: McpServiceCreateRequest,
): Promise<AxiosResponse<McpServiceDetailRecord>> {
  return api.post("/mcp-services", data);
}

/** 更新 MCP 服务 */
export function updateMcpService(
  id: string,
  data: McpServiceUpdateRequest,
): Promise<AxiosResponse<McpServiceDetailRecord>> {
  return api.patch(`/mcp-services/${id}`, data);
}

/** 删除 MCP 服务 */
export function deleteMcpService(id: string): Promise<AxiosResponse<void>> {
  return api.delete(`/mcp-services/${id}`);
}

/** 发现工具 */
export function discoverMcpTools(
  id: string,
): Promise<AxiosResponse<McpServiceDiscoverResponse>> {
  return api.post(`/mcp-services/${id}/discover`);
}

/** 查看已发现的工具列表 */
export function listMcpTools(
  id: string,
): Promise<AxiosResponse<McpServiceToolItem[]>> {
  return api.get(`/mcp-services/${id}/tools`);
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/admin/src/services/mcpServices.ts
git commit -m "feat(admin): add MCP services API service layer"
```

---

## Task 8: 前端 MCP 服务管理页面

**Files:**
- Create: `apps/admin/src/pages/McpServices.tsx`

**Reference:**
- `apps/admin/src/pages/Skills.tsx` — 页面组件风格参考

- [ ] **Step 1: 创建页面组件**

创建 `apps/admin/src/pages/McpServices.tsx`：

```tsx
import { useEffect, useState } from "react";
import {
  Table,
  Button,
  Space,
  Tag,
  Switch,
  Modal,
  Form,
  Input,
  InputNumber,
  Radio,
  message,
  Typography,
  Popconfirm,
} from "antd";
import {
  PlusOutlined,
  SearchOutlined,
  DeleteOutlined,
  EditOutlined,
  MinusCircleOutlined,
} from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type {
  McpServiceRecord,
  McpServiceCreateRequest,
  McpServiceToolItem,
} from "../types/mcpService";
import {
  listMcpServices,
  createMcpService,
  updateMcpService,
  deleteMcpService,
  discoverMcpTools,
} from "../services/mcpServices";

const { Text, Paragraph } = Typography;
const { TextArea } = Input;

/** 类型标签颜色 */
const TYPE_COLORS: Record<string, string> = {
  sse: "blue",
  stdio: "purple",
};

export default function McpServices() {
  const [data, setData] = useState<McpServiceRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [discoveringId, setDiscoveringId] = useState<string | null>(null);
  const [form] = Form.useForm();
  const [serviceType, setServiceType] = useState<string>("sse");

  // ── 数据加载 ────────────────────────────────────────────────

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await listMcpServices();
      setData(res.data.items);
      setTotal(res.data.total);
    } catch {
      message.error("加载 MCP 服务列表失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // ── 操作处理 ────────────────────────────────────────────────

  const handleCreate = () => {
    setEditingId(null);
    form.resetFields();
    form.setFieldsValue({ type: "sse", is_enabled: true, sort_order: 0 });
    setServiceType("sse");
    setModalOpen(true);
  };

  const handleEdit = (record: McpServiceRecord) => {
    setEditingId(record.id);
    setServiceType(record.type);
    form.setFieldsValue({
      ...record,
      headers: record.headers
        ? Object.entries(record.headers).map(([key, value]) => ({ key, value }))
        : [],
      env: record.env
        ? Object.entries(record.env).map(([key, value]) => ({ key, value }))
        : [],
      args: record.args?.map((v) => ({ value: v })) || [],
    });
    setModalOpen(true);
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();

      // 转换 headers: [{key, value}] → {key: value}
      if (values.headers?.length) {
        const headers: Record<string, string> = {};
        for (const h of values.headers) {
          if (h.key?.trim()) headers[h.key.trim()] = h.value || "";
        }
        values.headers = Object.keys(headers).length ? headers : undefined;
      } else {
        values.headers = undefined;
      }

      // 转换 env: [{key, value}] → {key: value}
      if (values.env?.length) {
        const env: Record<string, string> = {};
        for (const e of values.env) {
          if (e.key?.trim()) env[e.key.trim()] = e.value || "";
        }
        values.env = Object.keys(env).length ? env : undefined;
      } else {
        values.env = undefined;
      }

      // 转换 args: [{value}] → [value]
      if (values.args?.length) {
        values.args = values.args.map((a: { value: string }) => a.value).filter(Boolean);
        if (!values.args.length) values.args = undefined;
      } else {
        values.args = undefined;
      }

      if (editingId) {
        await updateMcpService(editingId, values);
        message.success("更新成功");
      } else {
        await createMcpService(values as McpServiceCreateRequest);
        message.success("创建成功");
      }
      setModalOpen(false);
      fetchData();
    } catch (err) {
      const error = err as { response?: { data?: { detail?: string } } };
      if (error.response?.data?.detail) {
        message.error(error.response.data.detail);
      }
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteMcpService(id);
      message.success("删除成功");
      fetchData();
    } catch {
      message.error("删除失败");
    }
  };

  const handleToggleEnabled = async (id: string, enabled: boolean) => {
    try {
      await updateMcpService(id, { is_enabled: enabled });
      message.success(enabled ? "已启用" : "已禁用");
      fetchData();
    } catch {
      message.error("操作失败");
    }
  };

  const handleDiscover = async (id: string) => {
    setDiscoveringId(id);
    try {
      const res = await discoverMcpTools(id);
      message.success(`发现 ${res.data.discovered} 个工具`);
      fetchData();
    } catch (err) {
      const error = err as { response?: { data?: { detail?: string } } };
      message.error(error.response?.data?.detail || "工具发现失败，请检查服务配置");
    } finally {
      setDiscoveringId(null);
    }
  };

  // ── 展开行：工具列表 ───────────────────────────────────────

  const expandedRowRender = (record: McpServiceRecord) => {
    const toolColumns: ColumnsType<McpServiceToolItem> = [
      {
        title: "工具名称",
        dataIndex: "tool_name",
        width: 200,
        render: (name: string) => <Text code>{name}</Text>,
      },
      {
        title: "功能描述",
        dataIndex: "description",
        ellipsis: true,
      },
      {
        title: "入参定义",
        dataIndex: "input_schema",
        width: 300,
        render: (schema: Record<string, unknown> | null) =>
          schema ? (
            <Paragraph
              ellipsis={{ rows: 2, expandable: true }}
              style={{ marginBottom: 0, fontSize: 12 }}
            >
              <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>
                {JSON.stringify(schema, null, 2)}
              </pre>
            </Paragraph>
          ) : (
            <Text type="secondary">-</Text>
          ),
      },
    ];

    // 从 data 中找到对应记录的 tools（需要从详情接口获取，这里用已缓存的）
    // 由于列表接口不包含 tools，我们在展开时触发加载
    return (
      <ExpandedTools
        serviceId={record.id}
        toolCount={record.tool_count}
        columns={toolColumns}
      />
    );
  };

  // ── 表格列定义 ─────────────────────────────────────────────

  const columns: ColumnsType<McpServiceRecord> = [
    {
      title: "服务名称",
      dataIndex: "name",
      width: 160,
    },
    {
      title: "标识符",
      dataIndex: "slug",
      width: 160,
      render: (slug: string) => <Text code>{slug}</Text>,
    },
    {
      title: "类型",
      dataIndex: "type",
      width: 80,
      render: (type: string) => (
        <Tag color={TYPE_COLORS[type] || "default"}>{type.toUpperCase()}</Tag>
      ),
    },
    {
      title: "工具数",
      dataIndex: "tool_count",
      width: 80,
      render: (count: number) => (
        <Tag color={count > 0 ? "blue" : "default"}>{count}</Tag>
      ),
    },
    {
      title: "状态",
      dataIndex: "is_enabled",
      width: 80,
      render: (enabled: boolean, record: McpServiceRecord) => (
        <Switch
          checked={enabled}
          size="small"
          onChange={(checked) => handleToggleEnabled(record.id, checked)}
        />
      ),
    },
    {
      title: "描述",
      dataIndex: "description",
      ellipsis: true,
    },
    {
      title: "更新时间",
      dataIndex: "updated_at",
      width: 170,
      render: (t: string | null) => (t ? new Date(t).toLocaleString("zh-CN") : "-"),
    },
    {
      title: "操作",
      width: 220,
      render: (_: unknown, record: McpServiceRecord) => (
        <Space size="small">
          <Button
            type="link"
            size="small"
            icon={<SearchOutlined />}
            loading={discoveringId === record.id}
            onClick={() => handleDiscover(record.id)}
          >
            发现工具
          </Button>
          <Button
            type="link"
            size="small"
            icon={<EditOutlined />}
            onClick={() => handleEdit(record)}
          >
            编辑
          </Button>
          <Popconfirm
            title="确认删除此 MCP 服务？"
            onConfirm={() => handleDelete(record.id)}
          >
            <Button type="link" size="small" danger icon={<DeleteOutlined />}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  // ── 渲染 ───────────────────────────────────────────────────

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>MCP 服务管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>
          新增 MCP 服务
        </Button>
      </div>

      <Table
        rowKey="id"
        columns={columns}
        dataSource={data}
        loading={loading}
        expandable={{
          expandedRowRender,
          rowExpandable: (record) => record.tool_count > 0,
        }}
        pagination={{ total, pageSize: 50, showTotal: (t) => `共 ${t} 个服务` }}
      />

      {/* ── 创建/编辑弹窗 ────────────────────────────────────── */}
      <Modal
        title={editingId ? "编辑 MCP 服务" : "新增 MCP 服务"}
        open={modalOpen}
        onOk={handleSubmit}
        onCancel={() => setModalOpen(false)}
        width={640}
        destroyOnClose
      >
        <Form form={form} layout="vertical" preserve={false}>
          <Form.Item name="name" label="服务名称" rules={[{ required: true, message: "请输入服务名称" }]}>
            <Input placeholder="如：鲸准数据" maxLength={128} />
          </Form.Item>

          <Form.Item
            name="slug"
            label="标识符"
            rules={[
              { required: true, message: "请输入标识符" },
              { pattern: /^[a-z0-9][a-z0-9-]*$/, message: "仅允许小写字母、数字和连字符" },
            ]}
            extra="用作 Claude Code 配置中的 key，创建后不可修改"
          >
            <Input placeholder="如：jingdata-mcp" maxLength={64} disabled={!!editingId} />
          </Form.Item>

          <Form.Item name="type" label="连接类型" rules={[{ required: true }]}>
            <Radio.Group onChange={(e) => setServiceType(e.target.value)}>
              <Radio value="sse">SSE</Radio>
              <Radio value="stdio">STDIO</Radio>
            </Radio.Group>
          </Form.Item>

          <Form.Item name="description" label="描述">
            <TextArea rows={2} placeholder="服务功能描述" />
          </Form.Item>

          {/* ── SSE 字段 ──────────────────────────────────────── */}
          {serviceType === "sse" && (
            <>
              <Form.Item
                name="url"
                label="端点 URL"
                rules={[{ required: true, message: "请输入 SSE 端点 URL" }]}
              >
                <Input placeholder="https://mcp.example.com/sse" />
              </Form.Item>

              <Form.Item label="请求头">
                <Form.List name="headers">
                  {(fields, { add, remove }) => (
                    <>
                      {fields.map(({ key, name, ...restField }) => (
                        <Space key={key} style={{ display: "flex", marginBottom: 8 }} align="baseline">
                          <Form.Item {...restField} name={[name, "key"]} noStyle>
                            <Input placeholder="Header 名称" style={{ width: 180 }} />
                          </Form.Item>
                          <Form.Item {...restField} name={[name, "value"]} noStyle>
                            <Input placeholder="Header 值" style={{ width: 300 }} />
                          </Form.Item>
                          <MinusCircleOutlined onClick={() => remove(name)} />
                        </Space>
                      ))}
                      <Button type="dashed" onClick={() => add()} block icon={<PlusOutlined />}>
                        添加请求头
                      </Button>
                    </>
                  )}
                </Form.List>
              </Form.Item>
            </>
          )}

          {/* ── STDIO 字段 ────────────────────────────────────── */}
          {serviceType === "stdio" && (
            <>
              <Form.Item
                name="command"
                label="启动命令"
                rules={[{ required: true, message: "请输入启动命令" }]}
              >
                <Input placeholder="如：npx" />
              </Form.Item>

              <Form.Item label="命令参数">
                <Form.List name="args">
                  {(fields, { add, remove }) => (
                    <>
                      {fields.map(({ key, name, ...restField }) => (
                        <Space key={key} style={{ display: "flex", marginBottom: 8 }} align="baseline">
                          <Form.Item {...restField} name={[name, "value"]} noStyle>
                            <Input placeholder="参数值" style={{ width: 400 }} />
                          </Form.Item>
                          <MinusCircleOutlined onClick={() => remove(name)} />
                        </Space>
                      ))}
                      <Button type="dashed" onClick={() => add()} block icon={<PlusOutlined />}>
                        添加参数
                      </Button>
                    </>
                  )}
                </Form.List>
              </Form.Item>

              <Form.Item label="环境变量">
                <Form.List name="env">
                  {(fields, { add, remove }) => (
                    <>
                      {fields.map(({ key, name, ...restField }) => (
                        <Space key={key} style={{ display: "flex", marginBottom: 8 }} align="baseline">
                          <Form.Item {...restField} name={[name, "key"]} noStyle>
                            <Input placeholder="变量名" style={{ width: 180 }} />
                          </Form.Item>
                          <Form.Item {...restField} name={[name, "value"]} noStyle>
                            <Input placeholder="变量值" style={{ width: 300 }} />
                          </Form.Item>
                          <MinusCircleOutlined onClick={() => remove(name)} />
                        </Space>
                      ))}
                      <Button type="dashed" onClick={() => add()} block icon={<PlusOutlined />}>
                        添加环境变量
                      </Button>
                    </>
                  )}
                </Form.List>
              </Form.Item>
            </>
          )}

          <Space>
            <Form.Item name="sort_order" label="排序权重">
              <InputNumber min={0} />
            </Form.Item>
            <Form.Item name="is_enabled" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
        </Form>
      </Modal>
    </div>
  );
}

// ── 展开行子组件：异步加载工具列表 ─────────────────────────────

function ExpandedTools({
  serviceId,
  toolCount,
  columns,
}: {
  serviceId: string;
  toolCount: number;
  columns: ColumnsType<McpServiceToolItem>;
}) {
  const [tools, setTools] = useState<McpServiceToolItem[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (toolCount <= 0) return;
    setLoading(true);
    import("../services/mcpServices")
      .then((mod) => mod.listMcpTools(serviceId))
      .then((res) => setTools(res.data))
      .catch(() => message.error("加载工具列表失败"))
      .finally(() => setLoading(false));
  }, [serviceId, toolCount]);

  return (
    <Table
      rowKey="id"
      columns={columns}
      dataSource={tools}
      loading={loading}
      pagination={false}
      size="small"
    />
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/admin/src/pages/McpServices.tsx
git commit -m "feat(admin): add MCP services management page with CRUD and tool discovery"
```

---

## Task 9: 前端路由和菜单注册

**Files:**
- Modify: `apps/admin/src/App.tsx`

- [ ] **Step 1: 在 App.tsx 中注册 MCP 服务管理**

需要修改 `apps/admin/src/App.tsx` 三处：

**1) import 区域追加：**

```typescript
import McpServices from "./pages/McpServices";
```

（放在 `import AuditLogs` 之后）

**2) allMenuItems 数组中追加菜单项：**

在 `{ key: "/async-tasks", ... }` 行之后追加：

```typescript
{ key: "/mcp-services", icon: <ApiOutlined />, label: "MCP 服务管理", permission: "admin:config" },
```

同时在 import 图标处追加 `ApiOutlined`：

```typescript
import { ..., ApiOutlined } from "@ant-design/icons";
```

**3) Routes 中追加路由：**

在 `<Route path="/async-tasks" element={<AsyncTasks />} />` 之后追加：

```tsx
<Route path="/mcp-services" element={<McpServices />} />
```

- [ ] **Step 2: Commit**

```bash
git add apps/admin/src/App.tsx
git commit -m "feat(admin): register MCP services page in router and menu"
```

---

## Task 10: 权限配置更新

**Files:**
- Modify: `apps/server/middleware/rbac.py`

- [ ] **Step 1: 检查权限配置**

MCP 服务管理使用 `admin:config` 权限，该权限已存在于 `ROLE_PERMISSIONS` 中的 `ADMIN` 角色。无需修改。

如果需要独立的 `mcp:manage` 权限，可在后续迭代中添加。当前复用 `admin:config` 即可。

- [ ] **Step 2: 验证无需改动，跳过此 Task**

---

## 文件变更总览

### 新增文件（6 个）

| # | 文件路径 | 说明 |
|---|----------|------|
| 1 | `apps/server/db/migrations/011_mcp_services.sql` | 迁移脚本 |
| 2 | `apps/server/models/mcp_service.py` | ORM 模型 |
| 3 | `apps/server/schemas/mcp_service.py` | Pydantic Schema |
| 4 | `apps/server/services/mcp_service_service.py` | Service 层 |
| 5 | `apps/server/routers/mcp_services.py` | API 路由 |
| 6 | `apps/admin/src/types/mcpService.ts` | TS 类型定义 |
| 7 | `apps/admin/src/services/mcpServices.ts` | API 封装 |
| 8 | `apps/admin/src/pages/McpServices.tsx` | 管理页面 |

### 修改文件（4 个）

| # | 文件路径 | 变更 |
|---|----------|------|
| 1 | `apps/server/models/enums.py` | 追加 `McpServiceType` |
| 2 | `apps/server/models/__init__.py` | 导出新模型和枚举 |
| 3 | `apps/server/routers/__init__.py` | 注册 `mcp_services` 模块 |
| 4 | `apps/server/main.py` | 挂载路由 |
| 5 | `apps/admin/src/App.tsx` | 注册菜单 + 路由 |
