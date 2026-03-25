"""AgentEngine — core reasoning entry point using Claude Agent SDK."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, AsyncIterator

from claude_agent_sdk import ClaudeSDKClient
from claude_agent_sdk.types import (
    ClaudeAgentOptions,
    ResultMessage,
)

from ..config import AppSettings, get_settings
from ..engine.tools import build_haier_mcp_server
from ..engine.session import SessionMapper
from ..engine.events import message_to_sse_events
from ..errors import AgentError
from ..skills.registry import SkillRegistry
from ..memory.manager import MemoryManager
from ..rag.retriever import Retriever
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Global map of correlation_id → active ClaudeSDKClient, so interrupt endpoint can signal stop.
# correlation_id = session_id (if resuming) or a temporary UUID (if new session).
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
        # For new sessions, generate a correlation_id upfront so the frontend
        # can call /interrupt before the SDK assigns a real session_id.
        self._original_session_id = session_id
        self.session_id = session_id or str(uuid.uuid4())
        self.project_id = project_id
        self.session_mapper = SessionMapper(self.settings.db_path, self.settings.sdk_cwd)
        self.memory_mgr = MemoryManager(self.settings)
        self.skill_registry = SkillRegistry(self.settings.skills_dir)
        self.retriever = Retriever(self.settings)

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
        correlation_id = self.session_id  # stable ID known to frontend

        # Build system prompt with RAG + memory context
        system_prompt = await self._build_system_prompt(user_message, context or {})

        # Build MCP server with Haier tools + dynamic skill tools
        haier_mcp = build_haier_mcp_server(self.skill_registry)

        # Configure SDK options
        # Note: allowed_tools left empty = all tools available.
        # We only restrict via disallowed_tools if needed.
        options = ClaudeAgentOptions(
            model=model,
            system_prompt=system_prompt,
            permission_mode=self.settings.sdk_permission_mode,
            max_turns=self.settings.sdk_max_turns,
            cwd=self.settings.sdk_cwd,
            mcp_servers={"haier-tools": haier_mcp},
            # Pass API key from keyring/config to SDK subprocess
            env={"ANTHROPIC_API_KEY": self.settings.anthropic_api_key},
            # Resume existing session, or start new
            resume=self.session_id if self._original_session_id else None,
        )

        # TODO(Phase 2): 维护 per-session 长连接池，复用 ClaudeSDKClient，
        # 避免每条消息都 fork 新 CLI 子进程（约 2-3s 启动延迟）。
        # SDK 支持同一 client 多次 query()，receive_response() 结束后可直接复用。
        client = ClaudeSDKClient(options=options)
        _active_clients[correlation_id] = client

        try:
            await client.connect()
            await client.query(user_message, session_id=self.session_id)

            async for message in client.receive_response():
                sse_events = message_to_sse_events(message)
                for event in sse_events:
                    yield event

                # ResultMessage signals end of turn — register session, emit done
                if isinstance(message, ResultMessage):
                    actual_session_id = message.session_id
                    self.session_id = actual_session_id
                    self.session_mapper.register(
                        actual_session_id, self.project_id
                    )

        except Exception as exc:
            logger.error("agent_run_error", error=str(exc))
            code = exc.code if isinstance(exc, AgentError) else "UNKNOWN"
            yield {"type": "error", "message": str(exc), "code": code}
        finally:
            try:
                await client.disconnect()
            except Exception:
                logger.warning("disconnect_failed", session_id=correlation_id)
            finally:
                _active_clients.pop(correlation_id, None)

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

    async def _build_system_prompt(
        self, user_message: str, context: dict[str, Any]
    ) -> str:
        """Build a system prompt with RAG context and memory."""
        parts: list[str] = [
            "你是 Haier Search Fund 的 AI 研究助手。",
            "你擅长帮助用户进行搜索基金研究、行业分析和尽职调查。",
            "始终使用中文回复，除非用户要求使用其他语言。",
        ]

        # Fetch RAG context and long-term memory concurrently
        rag_result, mem_result = await asyncio.gather(
            asyncio.to_thread(self.retriever.search, user_message, top_k=5),
            asyncio.to_thread(self.memory_mgr.list_long_term),
            return_exceptions=True,
        )

        if isinstance(rag_result, Exception):
            logger.warning("rag_retrieval_failed", error=str(rag_result))
        elif rag_result:
            parts.append("\n--- 相关知识库内容 ---")
            for hit in rag_result:
                parts.append(f"[来源: {hit.get('source', '?')}]\n{hit['text']}")
            parts.append("--- 结束 ---\n")

        if isinstance(mem_result, Exception):
            logger.warning("memory_load_failed", error=str(mem_result))
        elif mem_result:
            parts.append("\n--- 用户记忆 ---")
            for key, value, _cat in mem_result[:20]:
                parts.append(f"- {key}: {value}")
            parts.append("--- 结束 ---\n")

        # Inject context overrides
        if context.get("extra_instructions"):
            parts.append(context["extra_instructions"])

        return "\n".join(parts)
