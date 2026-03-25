"""SDK Message → SSE event conversion layer.

Produces events conforming to shared/schemas/agent_event.schema.json:
  thinking, text, tool_call, tool_result, artifact, error, done
"""

from __future__ import annotations

import json
from typing import Any

from claude_agent_sdk.types import (
    AssistantMessage,
    SystemMessage,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    ThinkingBlock,
    ToolResultBlock,
)


def _try_extract_artifact(text: str) -> dict[str, Any] | None:
    """Try to parse tool output as an artifact envelope.

    Artifacts are JSON objects with an `_artifact` key indicating the type
    (e.g. {"_artifact": "echarts", "option": {...}}).
    """
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and "_artifact" in parsed:
            artifact_type = parsed.pop("_artifact")
            return {
                "type": "artifact",
                "artifact_type": artifact_type,
                "data": parsed,
            }
    except (json.JSONDecodeError, TypeError):
        pass
    return None


def message_to_sse_events(message: Any) -> list[dict[str, Any]]:
    """Convert an SDK Message to a list of SSE-ready dicts.

    Output conforms to shared/schemas/agent_event.schema.json.
    """
    events: list[dict[str, Any]] = []

    if isinstance(message, AssistantMessage):
        # Track tool names by id so tool_result can include the tool name
        tool_names: dict[str, str] = {}

        for block in message.content:
            if isinstance(block, TextBlock):
                events.append({
                    "type": "text",
                    "content": block.text,
                })
            elif isinstance(block, ToolUseBlock):
                tool_names[block.id] = block.name
                events.append({
                    "type": "tool_call",
                    "call_id": block.id,
                    "tool": block.name,
                    "input": block.input,
                })
            elif isinstance(block, ThinkingBlock):
                events.append({
                    "type": "thinking",
                    "content": block.thinking,
                })
            elif isinstance(block, ToolResultBlock):
                content_text = ""
                if isinstance(block.content, str):
                    content_text = block.content
                elif isinstance(block.content, list):
                    content_text = json.dumps(block.content, ensure_ascii=False)

                tool_name = tool_names.get(block.tool_use_id, "")

                # Check if the tool output contains an artifact
                artifact = _try_extract_artifact(content_text)
                if artifact:
                    events.append(artifact)

                events.append({
                    "type": "tool_result",
                    "call_id": block.tool_use_id,
                    "tool": tool_name,
                    "output": content_text[:500],
                })

    # ResultMessage and SystemMessage are handled by agent.py directly
    # (ResultMessage triggers session registration + done event)

    return events
