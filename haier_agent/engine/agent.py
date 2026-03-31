"""AgentEngine — core reasoning entry point using Claude Agent SDK."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, AsyncIterator

from claude_agent_sdk import ClaudeSDKClient
from claude_agent_sdk.types import (
    ClaudeAgentOptions,
    ResultMessage,
    StreamEvent,
)
from .client_pool import get_client
try:
    from claude_agent_sdk.exceptions import InterruptedError as SDKInterruptedError
except ImportError:
    SDKInterruptedError = None  # type: ignore[assignment,misc]

from ..config import AppSettings, get_settings
from ..engine.tools import build_haier_mcp_server
from ..engine.session import SessionMapper
from ..engine.events import message_to_sse_events
from ..errors import AgentError
from ..memory.manager import MemoryManager
from ..rag.retriever import Retriever
from ..skills.registry import SkillRegistry
from ..utils.logger import get_logger

logger = get_logger(__name__)


class _NeverError(Exception):
    """Sentinel exception that is never raised; used when SDKInterruptedError is unavailable."""


# Project stages from shared/schemas/project_stages.json — hardcoded for portability
_PROJECT_STAGES: dict[str, dict[str, str]] = {
    "research": {"label": "立项调研", "desc": "项目初始阶段，收集行业信息、识别潜在标的"},
    "screening": {"label": "初筛通过", "desc": "通过初步筛选标准，进入候选池"},
    "due_diligence": {"label": "深度尽调", "desc": "深入调研目标公司，包括财务、法律、业务尽调"},
    "investment_review": {"label": "投决会审", "desc": "提交投资决策委员会审议"},
    "signing": {"label": "签约交割", "desc": "签订投资协议、完成资金交割"},
    "post_investment": {"label": "投后管理", "desc": "投资完成后的持续管理、增值服务与退出规划"},
}

# Global map of session key → active ClaudeSDKClient, so interrupt endpoint can signal stop.
# Both correlation_id and actual_session_id may point to the same client.
_active_clients: dict[str, ClaudeSDKClient] = {}


class AgentEngine:
    """Orchestrates a single reasoning turn via ClaudeSDKClient streaming."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        session_id: str = "",
        project_id: str = "default",
    ):
        self.settings = settings or get_settings()
        self._original_session_id = session_id
        self.session_id = session_id or str(uuid.uuid4())
        self.project_id = project_id
        self.session_mapper = SessionMapper(self.settings.db_path, self.settings.sdk_cwd)
        self.memory_mgr = MemoryManager(self.settings)
        self.retriever = Retriever(self.settings)
        self._session_title = ""

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(
        self,
        user_message: str,
        model: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Run one reasoning turn, yielding SSE-ready dicts."""
        model = model or self.settings.default_model
        correlation_id = self.session_id
        is_continuation = bool(self._original_session_id)
        if not is_continuation:
            self._session_title = user_message[:50]

        system_prompt = await self._build_system_prompt(
            user_message, context or {}, is_continuation=is_continuation,
        )
        haier_mcp = build_haier_mcp_server()

        options = ClaudeAgentOptions(
            model=model,
            system_prompt=system_prompt,
            permission_mode=self.settings.sdk_permission_mode,
            max_turns=self.settings.sdk_max_turns,
            cwd=self.settings.sdk_cwd,
            setting_sources=["user"],
            mcp_servers={"haier-tools": haier_mcp},
            env={
                k: v for k, v in {
                    "ANTHROPIC_API_KEY": self.settings.anthropic_api_key,
                    "ANTHROPIC_BASE_URL": self.settings.anthropic_base_url,
                    "ANTHROPIC_SMALL_FAST_MODEL": model,
                }.items() if v
            },
            resume=self.session_id if is_continuation else None,
            continue_conversation=is_continuation,
        )

        logger.info(
            "agent_run_start",
            session_id=self.session_id,
            use_resume=is_continuation,
            model=model,
        )

        try:
            async with get_client(options) as client:
                _active_clients[correlation_id] = client
                try:
                    await client.query(user_message, session_id=self.session_id)

                    response_parts: list[str] = []
                    # 跟踪是否已通过 StreamEvent 流式输出了文本，
                    # 若是则跳过 AssistantMessage 里的重复 text 事件
                    streamed_text = False

                    async for message in client.receive_response():
                        msg_type_name = type(message).__name__
                        logger.debug(
                            "sdk_message",
                            msg_type=msg_type_name,
                            preview=str(message)[:300],
                        )
                        if isinstance(message, StreamEvent):
                            streamed_text = True

                        sse_events = message_to_sse_events(message)
                        if sse_events:
                            logger.debug(
                                "sse_events_produced",
                                msg_type=msg_type_name,
                                count=len(sse_events),
                                events=[
                                    {k: v for k, v in e.items() if k in ("type", "call_id", "tool")}
                                    for e in sse_events
                                ],
                            )
                        for event in sse_events:
                            event_type = event.get("type")
                            if event_type == "text":
                                # 流式模式下 AssistantMessage 的完整文本是重复内容：
                                # 跳过 yield（前端已通过 StreamEvent 收到），但也不追加到 response_parts
                                if streamed_text and not isinstance(message, StreamEvent):
                                    continue
                                response_parts.append(event.get("content", ""))
                            yield event

                        if isinstance(message, ResultMessage):
                            actual_session_id = message.session_id
                            self.session_id = actual_session_id
                            self.session_mapper.register(
                                actual_session_id, self.project_id,
                                title=self._session_title,
                            )
                            # Register real session_id so cancel() works with either key
                            if actual_session_id != correlation_id:
                                _active_clients[actual_session_id] = client
                            yield {
                                "type": "session",
                                "session_id": actual_session_id,
                            }
                            usage = getattr(message, "usage", None)
                            if usage:
                                yield {
                                    "type": "usage",
                                    "input_tokens": getattr(usage, "input_tokens", 0),
                                    "output_tokens": getattr(usage, "output_tokens", 0),
                                }

                            # Fire-and-forget memory sync for real projects
                            if self.project_id and self.project_id != "default":
                                full_text = "".join(response_parts)
                                self._schedule_memory_sync(user_message, full_text, self.project_id)
                finally:
                    _active_clients.pop(correlation_id, None)
                    if self.session_id != correlation_id:
                        _active_clients.pop(self.session_id, None)
        except SDKInterruptedError if SDKInterruptedError is not None else _NeverError:
            logger.info("agent_interrupted", session_id=correlation_id)
            yield {"type": "error", "message": "用户中断推理", "code": "INTERRUPTED"}
        except Exception as exc:
            error_msg = str(exc)
            logger.error("agent_run_error", error=error_msg)
            code = getattr(exc, "code", "UNKNOWN") if isinstance(exc, AgentError) else "UNKNOWN"
            yield {"type": "error", "message": error_msg, "code": code}

    @classmethod
    async def cancel(cls, session_id: str) -> bool:
        """Signal cancellation for a running session via SDK interrupt."""
        client = _active_clients.get(session_id)
        if client is not None:
            try:
                await client.interrupt()
                return True
            except Exception as exc:
                logger.warning("interrupt_failed", error=str(exc))
                return False
        return False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _schedule_memory_sync(
        self, user_message: str, assistant_text: str, project_id: str
    ) -> None:
        """Fire-and-forget background task to extract and push memory."""
        import anthropic
        from ..memory.sync import MemorySyncClient

        settings = self.settings

        async def _sync():
            try:
                sync_client = MemorySyncClient(
                    settings,
                    anthropic_client=anthropic.AsyncAnthropic(
                        api_key=settings.anthropic_api_key,
                        base_url=settings.anthropic_base_url or None,
                    ),
                )
                messages = [
                    {"role": "user", "content": user_message},
                    {"role": "assistant", "content": assistant_text},
                ]
                await sync_client.extract_and_push(project_id, messages)
                await sync_client.close()
            except Exception as exc:
                logger.warning("background_memory_sync_failed", error=str(exc))

        asyncio.create_task(_sync())

    async def _build_system_prompt(
        self, user_message: str, context: dict[str, Any],
        *, is_continuation: bool = False,
    ) -> str:
        """Build a system prompt with project context, RAG and memory."""
        # 注入可用技能列表，避免 agent 用 Glob/Bash 盲目搜索
        reg = SkillRegistry()
        reg.scan()
        skill_lines = [
            f"- /{m['name']}: {m.get('description', '')}" for m in reg.all()
        ]
        skills_section = (
            "\n--- 可用技能（slash commands）---\n"
            + "\n".join(skill_lines)
            + "\n--- 结束 ---\n"
            if skill_lines else ""
        )

        parts: list[str] = [
            "你是 Haier Search Fund 的 AI 研究助手。",
            "你擅长帮助用户进行搜索基金研究、行业分析和尽职调查。",
            "始终使用中文回复，除非用户要求使用其他语言。",
            "你的工作目录是数据沙箱，不包含技能文件——请勿用 Glob/Bash 搜索技能，直接参考下方列表。",
        ]
        if is_continuation:
            parts.append("这是一个持续对话会话——你之前已与用户交流过。请基于之前的上下文继续回答，不要说'这是新对话'。")
        if skills_section:
            parts.append(skills_section)

        # Project context
        project_name = context.get("project_name")
        project_stage = context.get("project_stage")
        project_industry = context.get("project_industry")
        if project_name or project_stage or project_industry:
            parts.append("\n--- 当前项目 ---")
            if project_name:
                parts.append(f"项目名称: {project_name}")
            if project_stage:
                stage_info = _PROJECT_STAGES.get(project_stage)
                if stage_info:
                    parts.append(f"阶段: {stage_info['label']} — {stage_info['desc']}")
                else:
                    parts.append(f"阶段: {project_stage}")
            if project_industry:
                parts.append(f"行业: {project_industry}")
            parts.append("--- 结束 ---\n")

        rag_result, mem_result = await asyncio.gather(
            asyncio.to_thread(self.retriever.search, user_message, top_k=5),
            asyncio.to_thread(self.memory_mgr.list_long_term),
            return_exceptions=True,
        )

        if isinstance(rag_result, Exception):
            logger.warning("rag_retrieval_failed", error=str(rag_result))
            parts.append("\n[注意: 知识库暂时不可用，仅基于自身知识回答]\n")
        elif rag_result:
            parts.append("\n--- 相关知识库内容 ---")
            for hit in rag_result:
                parts.append(f"[来源: {hit.get('source', '?')}]\n{hit['text']}")
            parts.append("--- 结束 ---\n")

        if isinstance(mem_result, Exception):
            logger.warning("memory_load_failed", error=str(mem_result))
            parts.append("\n[注意: 记忆系统暂时不可用]\n")
        elif mem_result:
            parts.append("\n--- 用户记忆 ---")
            for key, value, _cat in mem_result[:20]:
                parts.append(f"- {key}: {value}")
            parts.append("--- 结束 ---\n")

        if context.get("extra_instructions"):
            parts.append(context["extra_instructions"])

        return "\n".join(parts)
