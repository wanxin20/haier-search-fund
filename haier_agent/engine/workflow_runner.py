"""工作流重放引擎 — 逐条指令在同一 agent session 内执行。

设计要点：
- 所有指令共享同一个 CLI 会话，通过 resume 机制让 CLI 原生上下文管理工作
- 不手动拼接上下文（原版的 accumulated_context 是冗余的）
- 每条指令直接作为 user_message 发送，模型自然看到完整历史
- SSE 事件注入 _instruction_index / _instruction_id 供前端按指令分段展示
"""

from __future__ import annotations

import uuid
from typing import Any, AsyncIterator

from ..config import get_settings
from ..utils.logger import get_logger
from .agent import AgentEngine

logger = get_logger(__name__)


class WorkflowRunner:
    """按顺序重放指令序列，所有指令共享同一 session。"""

    def __init__(
        self,
        instructions: list[dict[str, Any]],
        project_id: str = "default",
        user_id: str = "",
        model: str | None = None,
    ):
        self.instructions = instructions
        self.project_id = project_id
        self.user_id = user_id
        self.model = model
        self.execution_id = str(uuid.uuid4())
        # 所有指令共享同一 session_id
        self._session_id = ""

    async def run(self) -> AsyncIterator[dict[str, Any]]:
        """顺序执行所有指令，yield SSE 事件。"""
        settings = get_settings()
        model = self.model or settings.default_model
        total = len(self.instructions)

        yield {
            "type": "workflow_start",
            "execution_id": self.execution_id,
            "total_instructions": total,
        }

        for i, ins in enumerate(self.instructions):
            ins_id = ins.get("id", f"ins_{i}")
            content = ins.get("content", "").strip()
            if not content:
                continue

            yield {
                "type": "instruction_start",
                "execution_id": self.execution_id,
                "instruction_index": i,
                "instruction_id": ins_id,
                "content": content,
            }

            # 首条创建新 session，后续 resume 同一个
            engine = AgentEngine(
                settings=settings,
                session_id=self._session_id or "",
                project_id=self.project_id,
                user_id=self.user_id,
            )

            try:
                async for event in engine.run(user_message=content, model=model):
                    # 注入指令上下文供前端分段渲染
                    event["_instruction_index"] = i
                    event["_instruction_id"] = ins_id
                    yield event

                    # 捕获 session_id 供后续指令复用
                    if event.get("type") == "session" and event.get("session_id"):
                        self._session_id = event["session_id"]

            except Exception as exc:
                logger.error("instruction_exec_error", ins_id=ins_id, error=str(exc))
                yield {
                    "type": "instruction_complete",
                    "execution_id": self.execution_id,
                    "instruction_index": i,
                    "instruction_id": ins_id,
                    "status": "failed",
                    "error": str(exc),
                }
                yield {
                    "type": "workflow_complete",
                    "execution_id": self.execution_id,
                    "status": "failed",
                    "failed_instruction": ins_id,
                }
                return

            yield {
                "type": "instruction_complete",
                "execution_id": self.execution_id,
                "instruction_index": i,
                "instruction_id": ins_id,
                "status": "completed",
            }

        yield {
            "type": "workflow_complete",
            "execution_id": self.execution_id,
            "status": "completed",
            "total_instructions": total,
            "session_id": self._session_id,
        }
