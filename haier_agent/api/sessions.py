"""GET / DELETE /agent/sessions — session management endpoints."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from . import OkResponse, error_response
from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.client_pool import pool
from ..engine.session import SessionMapper
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SessionUsage(BaseModel):
    """会话持久化的 usage 数据，用于恢复上下文使用情况面板。"""
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0
    model: str = ""


class SessionInfo(BaseModel):
    session_id: str
    project_id: str
    title: str
    created_at: str
    updated_at: str
    usage: SessionUsage | None = None


class RenameRequest(BaseModel):
    title: str


def create_sessions_router() -> APIRouter:
    router = APIRouter()

    def _mapper() -> SessionMapper:
        settings = get_settings()
        return SessionMapper(settings.db_path)

    def _check_ownership(mapper: SessionMapper, session_id: str, user_id: str):
        """校验会话归属权。通过返回 None，否则返回错误响应。"""
        if not user_id:
            return None
        owner = mapper.get_session_owner(session_id)
        if owner is None:
            return error_response(404, "RESOURCE_NOT_FOUND", "会话不存在")
        if owner and owner != user_id:
            return error_response(403, "FORBIDDEN", "无权操作此会话")
        return None

    def _row_to_info(r: dict[str, Any]) -> SessionInfo:
        """将 DB row dict 转换为 SessionInfo（含 usage）。"""
        usage = None
        # usage 列存在且有非零值时才返回
        in_tok = r.get("last_input_tokens", 0) or 0
        out_tok = r.get("total_output_tokens", 0) or 0
        cost = r.get("total_cost_usd", 0) or 0
        model = r.get("last_model", "") or ""
        if in_tok or out_tok or cost:
            usage = SessionUsage(
                input_tokens=in_tok,
                output_tokens=out_tok,
                cost_usd=cost,
                model=model,
            )
        return SessionInfo(
            session_id=r["sdk_session_id"],
            project_id=r["project_id"],
            title=r["title"] or "",
            created_at=r["created_at"] or "",
            updated_at=r.get("updated_at") or r["created_at"] or "",
            usage=usage,
        )

    @router.get("/sessions", response_model=list[SessionInfo])
    async def list_sessions(
        project_id: str = Query("default"),
        user_id: str = Query(""),
        _=Depends(verify_local_token),
    ) -> list[SessionInfo]:
        mapper = _mapper()
        rows = mapper.get_project_sessions(project_id, user_id=user_id)
        return [_row_to_info(r) for r in rows]

    @router.get("/sessions/current", response_model=SessionInfo | None)
    async def get_current_session(
        project_id: str = Query(...),
        user_id: str = Query(""),
        _=Depends(verify_local_token),
    ):
        """获取项目的当前（最新）会话，按 user_id 过滤。"""
        mapper = _mapper()
        rows = mapper.get_project_sessions(project_id, user_id=user_id)
        if not rows:
            return None
        # 返回最新的一条（已按 created_at DESC 排序）
        return _row_to_info(rows[0])

    @router.get("/sessions/{session_id}/messages")
    async def get_session_messages(
        session_id: str,
        user_id: str = Query(""),
        _=Depends(verify_local_token),
    ):
        """获取某个会话的历史消息（从 Claude SDK 存储读取）。

        返回精简格式: [{role, content, thinking?}]，前端可直接渲染。
        当 user_id 非空时校验会话归属权。

        处理逻辑（核心不变量：一个 user turn 只产出一条 assistant 记录）：
        - 跳过无 message 属性的消息（ResultMessage、StreamEvent 等）
        - 跳过只包含 tool_result 的 UserMessage（工具结果回传，非用户输入）
        - 同一 user turn 内多个 AssistantMessage 的 text/thinking 全部累积，
          直到下一条真实用户输入或历史末尾才 flush —— 与直播流下 agentReducer
          的 ensureAssistant 行为一致（一轮对话一个气泡），避免重载后被拆散。
        """
        mapper = _mapper()
        if err := _check_ownership(mapper, session_id, user_id):
            return err
        try:
            # SDK 会话文件读取是同步 I/O（读 JSONL + JSON 解析），
            # 放到线程池避免阻塞事件循环
            raw = await asyncio.to_thread(
                mapper.get_session_history, session_id, 200,
            )
            results: list[dict[str, Any]] = []
            # 当前 user turn 的 assistant 合并缓冲
            pending_text: list[str] = []
            pending_thinking: list[str] = []

            def flush_assistant() -> None:
                """把累积的 text/thinking 合成一条 assistant 记录；两者皆空则跳过。"""
                if not pending_text and not pending_thinking:
                    return
                # 段间用 \n\n 分隔，markdown 渲染器保证段落视觉分隔
                content = "\n\n".join(pending_text).strip()
                entry: dict[str, Any] = {"role": "assistant", "content": content}
                if pending_thinking:
                    entry["thinking"] = "\n\n".join(pending_thinking)
                results.append(entry)
                pending_text.clear()
                pending_thinking.clear()

            for msg in raw:
                api_msg = getattr(msg, "message", None)
                if api_msg is None:
                    continue  # 跳过 ResultMessage、StreamEvent 等非对话消息

                if isinstance(api_msg, dict):
                    role = api_msg.get("role", "")
                    raw_content = api_msg.get("content", "")
                else:
                    role = getattr(api_msg, "role", "")
                    raw_content = getattr(api_msg, "content", "")

                if not role:
                    continue

                # ── UserMessage 处理 ──
                if role == "user":
                    if isinstance(raw_content, list):
                        # 跳过只含 tool_result 的 UserMessage（工具结果回传，非用户输入）
                        has_tool_result = any(
                            isinstance(b, dict) and b.get("type") == "tool_result"
                            for b in raw_content
                        )
                        if has_tool_result:
                            continue
                        # 列表形式的 content blocks：提取 text 部分
                        content = "\n".join(
                            b.get("text", "")
                            for b in raw_content
                            if isinstance(b, dict) and b.get("type") == "text"
                        )
                    else:
                        content = raw_content if isinstance(raw_content, str) else ""
                    if content:
                        # 遇到新一轮真实用户输入：先把前一轮累积的 assistant 落库
                        flush_assistant()
                        results.append({"role": "user", "content": content})
                    continue

                # ── AssistantMessage 处理（仅累积，不落库）──
                if role == "assistant":
                    if isinstance(raw_content, list):
                        for block in raw_content:
                            if not isinstance(block, dict):
                                continue
                            block_type = block.get("type", "")
                            if block_type == "text":
                                t = block.get("text", "")
                                if t:
                                    pending_text.append(t)
                            elif block_type == "thinking":
                                t = block.get("thinking", "")
                                if t:
                                    pending_thinking.append(t)
                    elif isinstance(raw_content, str) and raw_content:
                        pending_text.append(raw_content)
                    continue

            # 末尾残留：最后一轮 assistant，或 agent 被中断时纯工具调用留下的 thinking
            flush_assistant()

            return results
        except Exception as e:
            logger.warning("session_messages_failed", session_id=session_id, error=str(e))
            return []

    @router.patch("/sessions/{session_id}")
    async def rename_session(
        session_id: str,
        body: RenameRequest,
        user_id: str = Query(""),
        _=Depends(verify_local_token),
    ):
        """重命名会话标题。当 user_id 非空时校验归属权。"""
        mapper = _mapper()
        if err := _check_ownership(mapper, session_id, user_id):
            return err
        ok = mapper.update_title(session_id, body.title)
        if not ok:
            return error_response(404, "RESOURCE_NOT_FOUND", "会话不存在")
        logger.info("session_renamed", session_id=session_id, title=body.title)
        return OkResponse(ok=True)

    @router.delete("/sessions")
    async def delete_session(
        session_id: str = Query(...),
        user_id: str = Query(""),
        _=Depends(verify_local_token),
    ):
        """删除会话。当 user_id 非空时校验归属权。"""
        mapper = _mapper()
        if err := _check_ownership(mapper, session_id, user_id):
            return err
        # 先从连接池驱逐（断开对应的 CLI 进程），再删除 SQLite 记录
        await pool.evict(session_id)
        deleted = mapper.delete(session_id)
        if not deleted:
            return error_response(404, "RESOURCE_NOT_FOUND", "会话不存在")
        logger.info("session_deleted", session_id=session_id)
        return OkResponse(ok=True)

    return router
