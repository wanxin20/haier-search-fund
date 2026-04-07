"""Workflow execution engine — runs multi-step agent workflows.

步间共享同一个 CLI 会话（session_id），通过 resume + continue_conversation
复用上下文，避免每步重建引擎导致的上下文丢失。
"""

from __future__ import annotations

import uuid
from typing import Any, AsyncIterator

from ..config import get_settings
from ..utils.logger import get_logger
from .agent import AgentEngine

logger = get_logger(__name__)

# 单步输出截取最大字符数
_STEP_CONTEXT_BUDGET = 8000

# 累计上下文总预算：超出后丢弃最早的步骤输出，保留用户输入和最近步骤
_TOTAL_CONTEXT_BUDGET = 40000


class WorkflowRunner:
    """Execute a workflow definition step-by-step, yielding SSE events."""

    def __init__(
        self,
        workflow: dict[str, Any],
        project_id: str = "default",
        user_id: str = "",
    ):
        self.workflow = workflow
        self.project_id = project_id
        self.user_id = user_id
        self.execution_id = str(uuid.uuid4())
        self.results: list[dict[str, Any]] = []
        # 工作流级 session_id：所有步骤共享同一个 CLI 会话
        self._session_id = ""

    async def run(self, user_input: str) -> AsyncIterator[dict[str, Any]]:
        """Execute all steps sequentially, yielding SSE events for each."""
        steps = self.workflow.get("steps", [])
        settings = get_settings()

        yield {
            "type": "workflow_start",
            "execution_id": self.execution_id,
            "workflow_id": self.workflow["id"],
            "total_steps": len(steps),
        }

        accumulated_context = f"用户输入: {user_input}\n\n"

        for i, step in enumerate(steps):
            step_id = step.get("id", f"step_{i}")
            step_name = step.get("name", f"步骤 {i + 1}")
            step_type = step.get("type", "agent")
            step_prompt = step.get("config", {}).get("prompt", "")

            yield {
                "type": "workflow_step_start",
                "execution_id": self.execution_id,
                "step_index": i,
                "step_id": step_id,
                "step_name": step_name,
                "step_type": step_type,
            }

            if step_type == "human_review":
                yield {
                    "type": "workflow_step_complete",
                    "execution_id": self.execution_id,
                    "step_index": i,
                    "step_id": step_id,
                    "result": "等待人工审核确认",
                    "status": "paused",
                }
                continue

            full_prompt = (
                f"{step_prompt}\n\n"
                f"--- 上下文 ---\n{accumulated_context}"
            )

            # 首步创建新会话，后续步骤 resume 同一个 session
            engine = AgentEngine(
                settings=settings,
                session_id=self._session_id or "",
                project_id=self.project_id,
                user_id=self.user_id,
            )

            step_output_parts: list[str] = []
            try:
                async for event in engine.run(
                    user_message=full_prompt,
                    model=settings.default_model,
                ):
                    event["_step_index"] = i
                    event["_step_id"] = step_id
                    yield event

                    if event.get("type") == "text":
                        step_output_parts.append(event.get("content", ""))

                    # 捕获 session_id 供后续步骤复用
                    if event.get("type") == "session" and event.get("session_id"):
                        self._session_id = event["session_id"]

            except Exception as exc:
                logger.error("workflow_step_error", step=step_id, error=str(exc))
                yield {
                    "type": "workflow_step_complete",
                    "execution_id": self.execution_id,
                    "step_index": i,
                    "step_id": step_id,
                    "result": f"步骤执行失败: {exc}",
                    "status": "failed",
                }
                yield {
                    "type": "workflow_complete",
                    "execution_id": self.execution_id,
                    "status": "failed",
                    "failed_step": step_id,
                }
                return

            step_result = "".join(step_output_parts)
            self.results.append({"step_id": step_id, "result": step_result[:_STEP_CONTEXT_BUDGET]})
            accumulated_context += (
                f"\n--- {step_name} 输出 ---\n"
                f"{step_result[:_STEP_CONTEXT_BUDGET]}\n"
            )
            # 超出总预算时，保留尾部（最近的步骤上下文）
            if len(accumulated_context) > _TOTAL_CONTEXT_BUDGET:
                accumulated_context = accumulated_context[-_TOTAL_CONTEXT_BUDGET:]

            yield {
                "type": "workflow_step_complete",
                "execution_id": self.execution_id,
                "step_index": i,
                "step_id": step_id,
                "result": step_result[:500],
                "status": "completed",
            }

        yield {
            "type": "workflow_complete",
            "execution_id": self.execution_id,
            "status": "completed",
            "total_steps": len(steps),
        }
