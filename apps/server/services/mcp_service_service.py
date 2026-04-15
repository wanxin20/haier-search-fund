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
from apps.server.schemas.mcp_service import McpServiceResponse
from apps.server.utils.search import keyword_ilike_clause

logger = logging.getLogger(__name__)

_SLUG_PATTERN: re.Pattern[str] = re.compile(r"^[a-z0-9][a-z0-9-]*$")

# 走 HTTP 协议（需要 url + 可选 headers）的服务类型
_HTTP_TRANSPORTS: frozenset[McpServiceType] = frozenset(
    {McpServiceType.SSE, McpServiceType.STREAMABLE_HTTP}
)
_MCP_CLIENT_INFO: dict[str, str] = {"name": "haier-admin", "version": "1.0.0"}


class McpServiceService:
    """MCP 服务管理。"""

    # ── 查询 ──────────────────────────────────────────────────

    @staticmethod
    async def list_services(
        db: AsyncSession,
        *,
        is_enabled: bool | None = None,
        keyword: str | None = None,
    ) -> tuple[list[McpServiceResponse], int]:
        """列表查询，附带 tool_count。返回 (items, total)。"""
        stmt = select(McpService).order_by(
            McpService.sort_order, McpService.created_at.desc()
        )
        count_stmt = select(func.count(McpService.id))

        if is_enabled is not None:
            stmt = stmt.where(McpService.is_enabled == is_enabled)
            count_stmt = count_stmt.where(McpService.is_enabled == is_enabled)

        kw_clause = keyword_ilike_clause(
            keyword, McpService.name, McpService.slug, McpService.description
        )
        if kw_clause is not None:
            stmt = stmt.where(kw_clause)
            count_stmt = count_stmt.where(kw_clause)

        result = await db.execute(stmt)
        services = result.scalars().all()

        count_result = await db.execute(count_stmt)
        total = count_result.scalar() or 0

        items: list[McpServiceResponse] = []
        for svc in services:
            items.append(
                McpServiceResponse(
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
                )
            )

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
        if svc_type in _HTTP_TRANSPORTS and not kwargs.get("url"):
            raise BusinessError(code="MISSING_URL", message="HTTP 类型必须提供端点 URL")
        if svc_type == McpServiceType.STDIO and not kwargs.get("command"):
            raise BusinessError(
                code="MISSING_COMMAND", message="STDIO 类型必须提供启动命令"
            )

        svc = McpService(**kwargs)
        db.add(svc)
        await db.flush()
        # 刷新所有属性（标量 + 关联），避免 async session 下访问过期属性触发同步 lazy load
        await db.refresh(svc)
        return svc

    @staticmethod
    async def update_service(
        db: AsyncSession, service_id: UUID, **kwargs: Any
    ) -> McpService:
        """更新服务。slug 不可修改。"""
        svc = await McpServiceService.get_service(db, service_id)

        for field, value in kwargs.items():
            setattr(svc, field, value)

        if svc.type in _HTTP_TRANSPORTS and not svc.url:
            raise BusinessError(code="MISSING_URL", message="HTTP 类型必须提供端点 URL")
        if svc.type == McpServiceType.STDIO and not svc.command:
            raise BusinessError(
                code="MISSING_COMMAND", message="STDIO 类型必须提供启动命令"
            )

        await db.flush()
        await db.refresh(svc)
        return svc

    @staticmethod
    async def delete_service(db: AsyncSession, service_id: UUID) -> None:
        """删除服务（级联删除 tools）。"""
        svc = await McpServiceService.get_service(db, service_id)
        await db.delete(svc)
        await db.flush()

    # ── 工具发现 ──────────────────────────────────────────────

    @staticmethod
    async def discover_tools(
        db: AsyncSession, service_id: UUID
    ) -> list[McpServiceTool]:
        """连接 MCP 服务，调用 tools/list，全量替换工具记录。

        支持 SSE 与 Streamable HTTP 两种 HTTP 传输。
        """
        svc = await McpServiceService.get_service(db, service_id)

        if svc.type == McpServiceType.SSE:
            discover_fn = _discover_sse_tools
        elif svc.type == McpServiceType.STREAMABLE_HTTP:
            discover_fn = _discover_streamable_http_tools
        else:
            raise BusinessError(
                code="UNSUPPORTED_DISCOVER",
                message="当前仅支持 HTTP 类 MCP 服务的工具发现",
            )

        try:
            tools_data = await discover_fn(svc)
        except (
            httpx.HTTPStatusError,
            httpx.TimeoutException,
            httpx.ConnectError,
        ) as exc:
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
            # Streamable HTTP 在 Claude Code settings.json 中类型为 "http"
            cfg_type = "http" if svc.type == McpServiceType.STREAMABLE_HTTP else svc.type
            config: dict[str, Any] = {"type": cfg_type}
            if svc.type in _HTTP_TRANSPORTS:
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

    MCP SSE 传输协议：
    - GET /sse 建立 SSE 长连接，接收 endpoint 事件（session URL）和 message 事件（响应）
    - POST 到 session URL 发送 JSON-RPC 请求，POST 本身返回空响应（202）
    - 实际的 JSON-RPC 响应通过 SSE 流的 message 事件回传

    因此需要并发运行：SSE 流读取（接收响应）+ HTTP POST（发送请求）。
    """
    import asyncio

    base_url = svc.url
    if not base_url:
        raise BusinessError(code="MISSING_URL", message="SSE 端点 URL 为空")

    request_headers: dict[str, str] = {}
    if svc.headers:
        request_headers.update(svc.headers)

    # 用于跨协程通信的 Future
    loop = asyncio.get_event_loop()
    message_url_future: asyncio.Future[str] = loop.create_future()
    # JSON-RPC 响应 Future，按请求 id 索引
    pending_responses: dict[int, asyncio.Future[dict[str, Any]]] = {}

    async def _sse_reader() -> None:
        """持续读取 SSE 流，分发 endpoint 和 message 事件。"""
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(60.0, connect=10.0)
        ) as sse_client:
            async with sse_client.stream(
                "GET", base_url, headers=request_headers
            ) as resp:
                resp.raise_for_status()
                current_event: str = ""
                async for line in resp.aiter_lines():
                    if line.startswith("event:"):
                        current_event = line[len("event:") :].strip()
                    elif line.startswith("data:"):
                        data = line[len("data:") :].strip()
                        if (
                            current_event == "endpoint"
                            and not message_url_future.done()
                        ):
                            # 解析 session message URL
                            if data.startswith("/"):
                                parsed = urllib.parse.urlparse(base_url)
                                url = f"{parsed.scheme}://{parsed.netloc}{data}"
                            else:
                                url = data
                            message_url_future.set_result(url)
                        elif current_event == "message" and data:
                            # 解析 JSON-RPC 响应，分发给等待的 Future
                            try:
                                msg = json.loads(data)
                                msg_id = msg.get("id")
                                if msg_id is not None and msg_id in pending_responses:
                                    if not pending_responses[msg_id].done():
                                        pending_responses[msg_id].set_result(msg)
                            except json.JSONDecodeError:
                                pass
                    elif line == "":
                        # SSE 事件分隔符，重置 event 类型
                        current_event = ""

    async def _send_requests() -> dict[str, Any] | None:
        """等待 session URL 就绪后，依次发送握手和 tools/list 请求。"""
        # 等待 SSE 流返回 session URL
        message_url = await asyncio.wait_for(message_url_future, timeout=15.0)

        async with httpx.AsyncClient(timeout=30.0) as post_client:
            send_headers = {**request_headers, "Content-Type": "application/json"}

            # 1. initialize 请求
            pending_responses[1] = loop.create_future()
            await post_client.post(
                message_url,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": _MCP_CLIENT_INFO,
                    },
                },
                headers=send_headers,
            )
            await asyncio.wait_for(pending_responses[1], timeout=15.0)

            # 2. initialized 通知（无响应）
            await post_client.post(
                message_url,
                json={
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized",
                },
                headers=send_headers,
            )

            # 3. tools/list 请求
            pending_responses[2] = loop.create_future()
            await post_client.post(
                message_url,
                json={
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/list",
                    "params": {},
                },
                headers=send_headers,
            )
            tools_resp = await asyncio.wait_for(pending_responses[2], timeout=15.0)

        return tools_resp

    # 并发运行 SSE 读取器和请求发送器
    sse_task = asyncio.create_task(_sse_reader())
    try:
        tools_response = await _send_requests()
    finally:
        sse_task.cancel()
        try:
            await sse_task
        except asyncio.CancelledError:
            pass

    if tools_response and "result" in tools_response:
        return tools_response["result"].get("tools", [])

    return []


# ── 内部函数：Streamable HTTP MCP 工具发现 ────────────────────


def _parse_jsonrpc_response(resp: httpx.Response) -> dict[str, Any] | None:
    """从 application/json 或 text/event-stream 响应中解析首个 JSON-RPC 消息。"""
    content_type = resp.headers.get("content-type", "")
    if "text/event-stream" in content_type:
        # SSE 单次响应：取第一个 message 事件的 data 行
        for raw in resp.text.splitlines():
            if raw.startswith("data:"):
                data = raw[len("data:") :].strip()
                if data:
                    try:
                        return json.loads(data)
                    except json.JSONDecodeError:
                        continue
        return None
    if resp.content:
        return resp.json()
    return None


async def _discover_streamable_http_tools(svc: McpService) -> list[dict[str, Any]]:
    """Streamable HTTP 传输（MCP 2025-03-26 spec）的工具发现。

    单端点 POST JSON-RPC，响应可为 application/json 或 text/event-stream。
    会话通过 initialize 响应头 Mcp-Session-Id 建立，后续请求需回传该 header。
    """
    base_url = svc.url
    if not base_url:
        raise BusinessError(code="MISSING_URL", message="Streamable HTTP 端点 URL 为空")

    request_headers: dict[str, str] = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    if svc.headers:
        request_headers.update(svc.headers)

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(30.0, connect=10.0)
    ) as client:
        # 1. initialize
        init_resp = await client.post(
            base_url,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": _MCP_CLIENT_INFO,
                },
            },
            headers=request_headers,
        )
        init_resp.raise_for_status()
        # 仅需会话 ID；服务器 capabilities 暂不参与协商
        session_id = init_resp.headers.get("mcp-session-id")

        session_headers = dict(request_headers)
        if session_id:
            session_headers["Mcp-Session-Id"] = session_id

        # 2. initialized 通知（无响应内容）
        await client.post(
            base_url,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            headers=session_headers,
        )

        # 3. tools/list
        tools_resp = await client.post(
            base_url,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            headers=session_headers,
        )
        tools_resp.raise_for_status()
        msg = _parse_jsonrpc_response(tools_resp)

    if msg and "result" in msg:
        return msg["result"].get("tools", [])
    return []
