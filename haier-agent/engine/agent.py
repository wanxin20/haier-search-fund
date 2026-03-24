"""AgentEngine — core reasoning entry point using Claude Agent SDK."""

from __future__ import annotations

import asyncio
import time
from typing import Any, AsyncIterator, Optional

import anthropic

from ..config import AppSettings, get_settings
from ..engine.tools import build_tools
from ..engine.session import SessionManager
from ..engine.events import sdk_event_to_sse
from ..skills.registry import SkillRegistry
from ..memory.manager import MemoryManager
from ..rag.retriever import Retriever
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Global map of session_id → cancel event, so interrupt endpoint can signal stop.
_active_runs: dict[str, asyncio.Event] = {}


class AgentEngine:
    """Orchestrates a single reasoning turn: prompt → tool-use loop → streaming."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        session_id: str = "",
        project_id: str = "default",
    ):
        self.settings = settings or get_settings()
        self.session_id = session_id
        self.project_id = project_id
        self.client = anthropic.AsyncAnthropic(
            api_key=self.settings.anthropic_api_key or None,
        )
        self.session_mgr = SessionManager(self.settings.db_path)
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
        cancel_event = asyncio.Event()
        _active_runs[self.session_id] = cancel_event

        try:
            # 1. Persist the user message
            self.session_mgr.add_message(
                self.session_id, self.project_id, "user", user_message
            )

            # 2. Build tools list
            tools = self._collect_tools()

            # 3. Build system prompt
            system_prompt = await self._build_system_prompt(user_message, context or {})

            # 4. Load conversation history
            history = self.session_mgr.get_messages(self.session_id)
            messages = [
                {"role": m["role"], "content": m["content"]} for m in history
            ]

            # 5. Agentic loop
            assistant_text = ""
            while True:
                if cancel_event.is_set():
                    yield {"type": "interrupted", "session_id": self.session_id}
                    return

                yield {"type": "thinking", "message": "正在推理…"}

                response = await self.client.messages.create(
                    model=model,
                    max_tokens=self.settings.max_tokens,
                    system=system_prompt,
                    tools=tools,
                    messages=messages,
                )

                # Process content blocks
                tool_calls: list[dict] = []
                for block in response.content:
                    if cancel_event.is_set():
                        yield {"type": "interrupted", "session_id": self.session_id}
                        return

                    event = sdk_event_to_sse(block)
                    if event:
                        yield event

                    if block.type == "text":
                        assistant_text += block.text
                    elif block.type == "tool_use":
                        tool_calls.append(
                            {
                                "id": block.id,
                                "name": block.name,
                                "input": block.input,
                            }
                        )

                # Append assistant message to history
                messages.append({"role": "assistant", "content": response.content})

                # If no tool calls, we are done
                if response.stop_reason != "tool_use" or not tool_calls:
                    break

                # 6. Execute tool calls and feed results back
                tool_results = []
                for tc in tool_calls:
                    yield {
                        "type": "tool_call",
                        "name": tc["name"],
                        "input": tc["input"],
                    }
                    result = await self._execute_tool(tc["name"], tc["input"])
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": tc["id"],
                            "content": str(result),
                        }
                    )
                    yield {
                        "type": "tool_result",
                        "name": tc["name"],
                        "result": str(result)[:500],
                    }

                messages.append({"role": "user", "content": tool_results})

            # 7. Persist assistant response
            if assistant_text:
                self.session_mgr.add_message(
                    self.session_id, self.project_id, "assistant", assistant_text
                )

            yield {
                "type": "assistant_message",
                "content": assistant_text,
                "session_id": self.session_id,
            }

        finally:
            _active_runs.pop(self.session_id, None)

    @classmethod
    def cancel(cls, session_id: str) -> bool:
        """Signal cancellation for a running session."""
        ev = _active_runs.get(session_id)
        if ev is not None:
            ev.set()
            return True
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

        # Inject RAG context if available
        try:
            rag_hits = await asyncio.to_thread(
                self.retriever.search, user_message, top_k=5
            )
            if rag_hits:
                parts.append("\n--- 相关知识库内容 ---")
                for hit in rag_hits:
                    parts.append(f"[来源: {hit.get('source', '?')}]\n{hit['text']}")
                parts.append("--- 结束 ---\n")
        except Exception:
            logger.warning("rag_retrieval_failed")

        # Inject long-term memory
        try:
            memories = self.memory_mgr.list_long_term()
            if memories:
                parts.append("\n--- 用户记忆 ---")
                for key, value, _cat in memories[:20]:
                    parts.append(f"- {key}: {value}")
                parts.append("--- 结束 ---\n")
        except Exception:
            logger.warning("memory_load_failed")

        # Inject context overrides
        if context.get("extra_instructions"):
            parts.append(context["extra_instructions"])

        return "\n".join(parts)

    def _collect_tools(self) -> list[dict]:
        """Merge built-in tools with skill-derived tools."""
        tools = build_tools()
        self.skill_registry.scan()
        tools.extend(self.skill_registry.as_tools())
        return tools

    async def _execute_tool(self, name: str, input_data: dict) -> Any:
        """Dispatch a tool call to the appropriate handler."""
        from ..engine.tools import TOOL_HANDLERS
        from ..skills.executor import SkillExecutor

        handler = TOOL_HANDLERS.get(name)
        if handler is not None:
            if asyncio.iscoroutinefunction(handler):
                return await handler(**input_data)
            return await asyncio.to_thread(handler, **input_data)

        # Fall back to skill executor
        executor = SkillExecutor(self.settings.skills_dir)
        return await executor.execute(name, input_data)
