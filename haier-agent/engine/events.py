"""SDK Event to SSE AgentEvent conversion layer."""

from __future__ import annotations

from typing import Any


def sdk_event_to_sse(block: Any) -> dict[str, Any] | None:
    """Convert an Anthropic content block to an SSE-friendly dict.

    Returns *None* if the block type is not relevant for SSE.
    """
    block_type = getattr(block, "type", None)

    if block_type == "text":
        return {
            "type": "text_delta",
            "content": block.text,
        }

    if block_type == "tool_use":
        return {
            "type": "tool_call",
            "name": block.name,
            "input": block.input,
            "tool_use_id": block.id,
        }

    if block_type == "thinking":
        return {
            "type": "thinking",
            "content": getattr(block, "thinking", ""),
        }

    # Unknown / unsupported block
    return None


def format_sse_event(data: dict[str, Any], event_type: str | None = None) -> str:
    """Format a dict as an SSE text frame.

    Example output::

        event: text_delta
        data: {"content": "hello"}

    """
    import json

    lines: list[str] = []
    if event_type:
        lines.append(f"event: {event_type}")
    lines.append(f"data: {json.dumps(data, ensure_ascii=False)}")
    lines.append("")
    lines.append("")
    return "\n".join(lines)
