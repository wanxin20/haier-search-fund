"""POST /agent/node/execute — 单节点独立执行端点。

Web 编排工作流时，逐节点调用此端点。每个节点是一个独立的 agent 会话，
支持自定义 system_prompt / model / tools / mcp_servers / skills。
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.agent import AgentEngine
from ..engine.client_pool import pool
from ..utils.logger import get_logger
from ..utils.streaming import sse_encode, sse_comment

HEARTBEAT_INTERVAL = 15  # seconds

logger = get_logger(__name__)


class NodeExecuteRequest(BaseModel):
    """单节点执行请求体。

    Web 端编排工作流时，每个节点独立调用此端点。
    input 来自上游节点的输出或用户原始输入。
    """
    system_prompt: str = Field(..., description="节点的 system prompt")
    input: str = Field(..., description="输入文本（上游输出或用户原始输入）")
    model: str | None = Field(None, description="模型，默认继承全局配置")
    tools: list[str] | None = Field(None, description="工具白名单")
    mcp_servers: list[str] | None = Field(None, description="MCP 服务器列表")
    skills: list[str] | None = Field(None, description="技能列表")
    max_turns: int = Field(20, description="最大推理轮次")
    project_id: str = "default"
    user_id: str = ""


def create_node_router() -> APIRouter:
    router = APIRouter()

    @router.post("/node/execute")
    async def execute_node(
        body: NodeExecuteRequest,
        request: Request,
        _=Depends(verify_local_token),
    ):
        """执行单个工作流节点。

        每个节点创建独立的 agent 会话（不复用 session），
        用 body.system_prompt 作为额外指令注入 context，
        body.input 作为用户消息发送给 agent。
        """
        settings = get_settings()

        # 每个节点都是独立会话，不传 session_id
        engine = AgentEngine(
            settings=settings,
            session_id="",
            project_id=body.project_id,
            user_id=body.user_id,
        )

        model = body.model or settings.default_model

        # 将节点配置通过 context 传递给 engine
        node_context: dict = {
            "extra_instructions": body.system_prompt,
        }
        # 工具/MCP/技能限制通过 context 传递，engine 侧读取
        if body.tools is not None:
            node_context["allowed_tools"] = body.tools
        if body.mcp_servers is not None:
            node_context["allowed_mcp_servers"] = body.mcp_servers
        if body.skills is not None:
            node_context["allowed_skills"] = body.skills
        if body.max_turns:
            node_context["max_turns"] = body.max_turns

        async def event_stream():
            _SENTINEL = object()
            queue: asyncio.Queue = asyncio.Queue()

            async def _producer():
                try:
                    async for event in engine.run(
                        user_message=body.input,
                        model=model,
                        context=node_context,
                    ):
                        await queue.put(event)
                finally:
                    await queue.put(_SENTINEL)

            task = asyncio.create_task(_producer())
            try:
                while True:
                    try:
                        item = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_INTERVAL)
                    except asyncio.TimeoutError:
                        yield sse_comment("keepalive")
                        continue
                    if item is _SENTINEL:
                        break
                    yield sse_encode(item)
            except Exception as exc:
                logger.error("node_stream_error", error=str(exc))
                yield sse_encode({"type": "error", "message": str(exc), "code": "NODE_ERROR"})
            finally:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                # 节点执行完毕或中断，立即驱逐 CLI 进程释放内存
                await pool.evict(engine.session_id)
            yield sse_encode({"type": "done"})

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Session-Id": engine.session_id,
            },
        )

    return router
