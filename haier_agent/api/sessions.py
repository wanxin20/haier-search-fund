"""GET / DELETE /agent/sessions — session management endpoints."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from . import OkResponse, error_response
from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.session import SessionMapper
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SessionInfo(BaseModel):
    session_id: str
    project_id: str
    title: str
    created_at: str


class RenameRequest(BaseModel):
    title: str


def create_sessions_router() -> APIRouter:
    router = APIRouter()

    def _mapper() -> SessionMapper:
        settings = get_settings()
        return SessionMapper(settings.db_path, settings.sdk_cwd)

    @router.get("/sessions", response_model=list[SessionInfo])
    async def list_sessions(
        project_id: str = Query("default"),
        _=Depends(verify_local_token),
    ) -> list[SessionInfo]:
        mapper = _mapper()
        rows = mapper.get_project_sessions(project_id)
        return [
            SessionInfo(
                session_id=r["sdk_session_id"],
                project_id=r["project_id"],
                title=r["title"] or "",
                created_at=r["created_at"] or "",
            )
            for r in rows
        ]

    @router.get("/sessions/current", response_model=SessionInfo | None)
    async def get_current_session(
        project_id: str = Query(...),
        _=Depends(verify_local_token),
    ):
        """获取项目的当前（最新）会话。一个项目只对应一个活跃会话。"""
        mapper = _mapper()
        rows = mapper.get_project_sessions(project_id)
        if not rows:
            return None
        # 返回最新的一条（已按 created_at DESC 排序）
        r = rows[0]
        return SessionInfo(
            session_id=r["sdk_session_id"],
            project_id=r["project_id"],
            title=r["title"] or "",
            created_at=r["created_at"] or "",
        )

    @router.get("/sessions/{session_id}/messages")
    async def get_session_messages(
        session_id: str,
        _=Depends(verify_local_token),
    ):
        """获取某个会话的历史消息（从 Claude SDK 存储读取）。

        返回精简格式: [{role, content, thinking?}]，前端可直接渲染。

        处理逻辑：
        - 跳过无 message 属性的消息（ResultMessage、StreamEvent 等）
        - 跳过只包含 tool_result 的 UserMessage（工具结果回传，非用户输入）
        - 合并连续的 AssistantMessage：工具调用中间步骤的 thinking 累积到
          最终有文本输出的 AssistantMessage 上，无文本的中间步骤被折叠
        """
        mapper = _mapper()
        try:
            # SDK 会话文件读取是同步 I/O（读 JSONL + JSON 解析），
            # 放到线程池避免阻塞事件循环
            raw = await asyncio.to_thread(
                mapper.get_session_history, session_id, 200,
            )
            results: list[dict[str, Any]] = []
            # 累积连续 assistant 消息的 thinking（多步工具调用场景）
            pending_thinking: list[str] = []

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
                        results.append({"role": "user", "content": content})
                    continue

                # ── AssistantMessage 处理 ──
                if role == "assistant":
                    text_parts: list[str] = []
                    thinking_parts: list[str] = []

                    if isinstance(raw_content, list):
                        for block in raw_content:
                            if not isinstance(block, dict):
                                continue
                            block_type = block.get("type", "")
                            if block_type == "text":
                                text_parts.append(block.get("text", ""))
                            elif block_type == "thinking":
                                t = block.get("thinking", "")
                                if t:
                                    thinking_parts.append(t)
                    elif isinstance(raw_content, str) and raw_content:
                        text_parts.append(raw_content)

                    content = "\n".join(text_parts).strip()

                    if not content:
                        # 无文本输出的中间步骤（纯工具调用）：
                        # 暂存 thinking，等待后续有文本的 AssistantMessage
                        pending_thinking.extend(thinking_parts)
                        continue

                    # 有文本输出：合并之前累积的 thinking
                    pending_thinking.extend(thinking_parts)
                    entry: dict[str, Any] = {"role": "assistant", "content": content}
                    if pending_thinking:
                        entry["thinking"] = "\n\n".join(pending_thinking)
                    pending_thinking.clear()
                    results.append(entry)

            # 会话末尾可能有未消费的 thinking（agent 被中断、纯工具调用未完成）
            if pending_thinking:
                results.append({
                    "role": "assistant",
                    "content": "",
                    "thinking": "\n\n".join(pending_thinking),
                })

            return results
        except Exception as e:
            logger.warning("session_messages_failed", session_id=session_id, error=str(e))
            return []

    @router.patch("/sessions/{session_id}")
    async def rename_session(
        session_id: str,
        body: RenameRequest,
        _=Depends(verify_local_token),
    ):
        """重命名会话标题。"""
        mapper = _mapper()
        ok = mapper.update_title(session_id, body.title)
        if not ok:
            return error_response(404, "RESOURCE_NOT_FOUND", "会话不存在")
        logger.info("session_renamed", session_id=session_id, title=body.title)
        return OkResponse(ok=True)

    @router.delete("/sessions")
    async def delete_session(
        session_id: str = Query(...),
        _=Depends(verify_local_token),
    ):
        mapper = _mapper()
        deleted = mapper.delete(session_id)
        if not deleted:
            return error_response(404, "RESOURCE_NOT_FOUND", "会话不存在")
        logger.info("session_deleted", session_id=session_id)
        return OkResponse(ok=True)

    return router
