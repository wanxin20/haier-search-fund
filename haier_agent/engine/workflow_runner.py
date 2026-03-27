"""Workflow execution engine — runs multi-step agent workflows."""

from __future__ import annotations

import uuid
from typing import Any, AsyncIterator

from ..config import get_settings
from ..utils.logger import get_logger
from .agent import AgentEngine

logger = get_logger(__name__)


class WorkflowRunner:
    """Execute a workflow definition step-by-step, yielding SSE events."""

    def __init__(self, workflow: dict[str, Any], project_id: str = "default"):
        self.workflow = workflow
        self.project_id = project_id
        self.execution_id = str(uuid.uuid4())
        self.results: list[dict[str, Any]] = []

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
                # Human review steps pause and yield a marker
                yield {
                    "type": "workflow_step_complete",
                    "execution_id": self.execution_id,
                    "step_index": i,
                    "step_id": step_id,
                    "result": "等待人工审核确认",
                    "status": "paused",
                }
                continue

            # Build the prompt for this step
            full_prompt = (
                f"{step_prompt}\n\n"
                f"--- 上下文 ---\n{accumulated_context}"
            )

            # Run agent for this step
            engine = AgentEngine(
                settings=settings,
                project_id=self.project_id,
            )

            step_output_parts: list[str] = []
            try:
                async for event in engine.run(
                    user_message=full_prompt,
                    model=settings.default_model,
                ):
                    # Forward agent events with step context
                    event["_step_index"] = i
                    event["_step_id"] = step_id
                    yield event

                    if event.get("type") == "text":
                        step_output_parts.append(event.get("content", ""))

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
            self.results.append({"step_id": step_id, "result": step_result[:2000]})
            accumulated_context += f"\n--- {step_name} 输出 ---\n{step_result[:2000]}\n"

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
