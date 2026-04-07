"""MCP 服务管理 — CRUD + 工具发现。"""
from __future__ import annotations

import json
import logging
import re
import urllib.parse
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import BusinessError, ConflictError, NotFoundError
from apps.server.models.enums import McpServiceType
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

        exists = await db.execute(select(McpService.id).where(McpService.slug == slug))
        if exists.scalar_one_or_none() is not None:
            raise ConflictError(f"slug「{slug}」已被使用")

        svc_type = kwargs.get("type", McpServiceType.SSE)
        if svc_type == McpServiceType.SSE and not kwargs.get("url"):
            raise BusinessError(code="MISSING_URL", message="SSE 类型必须提供端点 URL")
        if svc_type == McpServiceType.STDIO and not kwargs.get("command"):
            raise BusinessError(code="MISSING_COMMAND", message="STDIO 类型必须提供启动命令")

        svc = McpService(**kwargs)
        db.add(svc)
        await db.flush()
        # 刷新关联，避免 async session 下访问 tools 触发同步 lazy load
        await db.refresh(svc, ["tools"])
        return svc

    @staticmethod
    async def update_service(db: AsyncSession, service_id: UUID, **kwargs: Any) -> McpService:
        """更新服务。slug 不可修改。"""
        svc = await McpServiceService.get_service(db, service_id)

        for field, value in kwargs.items():
            setattr(svc, field, value)

        if svc.type == McpServiceType.SSE and not svc.url:
            raise BusinessError(code="MISSING_URL", message="SSE 类型必须提供端点 URL")
        if svc.type == McpServiceType.STDIO and not svc.command:
            raise BusinessError(code="MISSING_COMMAND", message="STDIO 类型必须提供启动命令")

        await db.flush()
        await db.refresh(svc, ["tools"])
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
        """
        svc = await McpServiceService.get_service(db, service_id)

        if svc.type != McpServiceType.SSE:
            raise BusinessError(
                code="UNSUPPORTED_DISCOVER",
                message="当前仅支持 SSE 类型 MCP 服务的工具发现",
            )

        try:
            tools_data = await _discover_sse_tools(svc)
        except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.ConnectError) as exc:
            logger.warning("MCP 工具发现失败 [%s]: %s", svc.slug, exc)
            raise BusinessError(
                code="DISCOVER_FAILED",
                message=f"连接 MCP 服务失败: {exc}",
            ) from exc
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logger.warning("MCP 工具发现响应解析失败 [%s]: %s", svc.slug, exc)
            raise BusinessError(
                code="DISCOVER_PARSE_ERROR",
                message=f"MCP 服务响应格式异常: {exc}",
            ) from exc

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
            if svc.type == McpServiceType.SSE:
                config["url"] = svc.url
                if svc.headers:
                    config["headers"] = svc.headers
            elif svc.type == McpServiceType.STDIO:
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

    MCP 协议流程：
    1. GET /sse → 接收 endpoint 事件（包含 session message URL）
    2. POST 到 session URL → 发送 initialize 请求
    3. POST 到 session URL → 发送 notifications/initialized
    4. POST 到 session URL → 发送 tools/list 请求
    5. 解析响应中的 tools 数组
    """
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
    async with client.stream("GET", sse_url, headers=headers) as resp:
        resp.raise_for_status()
        current_event: str = ""
        async for line in resp.aiter_lines():
            if line.startswith("event:"):
                current_event = line[len("event:"):].strip()
            elif line.startswith("data:") and current_event == "endpoint":
                data = line[len("data:"):].strip()
                if data.startswith("/"):
                    parsed = urllib.parse.urlparse(sse_url)
                    return f"{parsed.scheme}://{parsed.netloc}{data}"
                if data.startswith("http"):
                    return data

    raise BusinessError(code="SSE_CONNECT_FAILED", message="无法从 SSE 端点获取 session URL")


async def _post_json_rpc(
    client: httpx.AsyncClient,
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
) -> dict[str, Any] | None:
    """发送 JSON-RPC 请求，返回解析后的响应。通知类请求（无 id）返回 None。"""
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
