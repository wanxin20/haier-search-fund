"""SDK Message → SSE event conversion layer.

Produces events conforming to shared/schemas/agent_event.schema.json:
  thinking, text, tool_call, tool_result, artifact, error, done
"""

from __future__ import annotations

import json
from typing import Any

from claude_agent_sdk.types import (
    AssistantMessage,
    ResultMessage,
    StreamEvent,
    SystemMessage,
    TaskNotificationMessage,
    UserMessage,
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


def _extract_tool_result_content(block: ToolResultBlock) -> str:
    """Serialize a ToolResultBlock's content to a plain string.

    For MCP tool results the content is a list of typed blocks
    (e.g. [{"type": "text", "text": "..."}]). We join the text
    values so downstream artifact detection can find _artifact JSON.
    """
    if isinstance(block.content, str):
        return block.content
    if isinstance(block.content, list):
        texts = [
            item["text"] for item in block.content
            if isinstance(item, dict) and item.get("type") == "text" and "text" in item
        ]
        if texts:
            return "\n".join(texts)
        return json.dumps(block.content, ensure_ascii=False)
    return ""


def message_to_sse_events(message: Any) -> list[dict[str, Any]]:
    """Convert an SDK Message to a list of SSE-ready dicts.

    Output conforms to shared/schemas/agent_event.schema.json.
    """
    events: list[dict[str, Any]] = []

    # ── 流式 delta 事件（用于逐 token 流式输出）──────────────────────────
    if isinstance(message, StreamEvent):
        event = message.event
        event_type = event.get("type", "")

        if event_type == "content_block_delta":
            delta = event.get("delta", {})
            delta_type = delta.get("type", "")
            if delta_type == "text_delta":
                text = delta.get("text", "")
                if text:
                    events.append({"type": "text", "content": text})
            elif delta_type == "thinking_delta":
                thinking = delta.get("thinking", "")
                if thinking:
                    events.append({"type": "thinking", "content": thinking})

        return events

    # ── 完整 AssistantMessage（tool_call + 非流式 text 兜底）────────────
    if isinstance(message, AssistantMessage):
        for block in message.content:
            if isinstance(block, TextBlock):
                # 只在没有 StreamEvent 流式输出时才发 text（兜底）
                # 如果已经通过 StreamEvent 流式了，这里会重复 — 由 agent.py 控制
                events.append({"type": "text", "content": block.text})
            elif isinstance(block, ToolUseBlock):
                events.append({
                    "type": "tool_call",
                    "call_id": block.id,
                    "tool": block.name,
                    "input": block.input,
                })
            elif isinstance(block, ThinkingBlock):
                events.append({"type": "thinking", "content": block.thinking})

    # ── TaskNotificationMessage：工具/技能执行完成通知 ───────────────────
    elif isinstance(message, TaskNotificationMessage):
        # tool_use_id 对应之前 ToolUseBlock.id，用于前端匹配
        call_id = message.tool_use_id or ""
        status = str(message.status) if message.status else "unknown"
        summary = message.summary or ""
        output = f"[{status}] {summary}".strip()
        events.append({
            "type": "tool_result",
            "call_id": call_id,
            "tool": "",
            "output": output[:500],
        })

    # ── UserMessage：工具结果 ─────────────────────────────────────────────
    elif isinstance(message, UserMessage):
        # 优先从 content 中的 ToolResultBlock 提取（有精确的 tool_use_id）
        handled_by_blocks = False
        if isinstance(message.content, list):
            for block in message.content:
                if isinstance(block, ToolResultBlock):
                    handled_by_blocks = True
                    content_text = _extract_tool_result_content(block)
                    artifact = _try_extract_artifact(content_text)
                    if artifact:
                        events.append(artifact)
                    events.append({
                        "type": "tool_result",
                        "call_id": block.tool_use_id,
                        "tool": "",
                        "output": content_text[:500],
                    })

        # 兜底：content 中没有 ToolResultBlock 时，用顶层 tool_use_result
        if not handled_by_blocks:
            tool_use_result = getattr(message, "tool_use_result", None)
            if tool_use_result is not None:
                content_text = (
                    tool_use_result
                    if isinstance(tool_use_result, str)
                    else json.dumps(tool_use_result, ensure_ascii=False)
                )
                call_id = message.parent_tool_use_id or ""
                artifact = _try_extract_artifact(content_text)
                if artifact:
                    events.append(artifact)
                events.append({
                    "type": "tool_result",
                    "call_id": call_id,
                    "tool": "",
                    "output": content_text[:500],
                })

    # ResultMessage 和普通 SystemMessage 在 agent.py 中直接处理

    return events
