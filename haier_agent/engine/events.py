"""SDK Message → SSE event conversion layer.

Produces events conforming to shared/schemas/agent_event.schema.json:
  thinking, text, tool_call, tool_result, artifact, error, done
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from claude_agent_sdk.types import (
    AssistantMessage,
    ResultMessage,
    StreamEvent,
    SystemMessage,
    TaskNotificationMessage,
    TaskStartedMessage,
    TaskProgressMessage,
    UserMessage,
    TextBlock,
    ToolUseBlock,
    ThinkingBlock,
    ToolResultBlock,
)


# ── 常量 ──────────────────────────────────────────────────────────────────

# 文件产物内容最大长度（50KB），避免 SSE 负载过大
_MAX_ARTIFACT_CONTENT_LEN = 50_000

# 文件内容低于此阈值不生成产物（过滤错误消息、小配置文件等）
_READ_ARTIFACT_MIN_LEN = 500


# ── 无状态辅助函数（模块级，不受并发影响）────────────────────────────────

# 文档类扩展名 — 视为最终交付物显示在结果区。
# 不含 .json/.yaml/.xml 等结构化数据文件，避免中间产物污染结果区。
_RESULT_EXTENSIONS = frozenset({
    ".md", ".txt", ".csv", ".html",
    ".docx", ".doc", ".pdf", ".xlsx", ".xls", ".pptx", ".ppt",
})


def _make_file_artifact(file_path: str, content: str | None = None) -> dict[str, Any]:
    """构造 file 类型 artifact 事件，内容超过阈值自动截断。

    is_result=True 的文档类文件显示在结果区，
    is_result=False 的脚本/代码文件仅在对话区显示文件名卡片。
    """
    ext = os.path.splitext(file_path)[1].lower()
    data: dict[str, Any] = {
        "file_name": os.path.basename(file_path),
        "file_path": file_path,
        "is_result": ext in _RESULT_EXTENSIONS,
    }
    if isinstance(content, str) and content:
        data["content"] = content[:_MAX_ARTIFACT_CONTENT_LEN]
        data["truncated"] = len(content) > _MAX_ARTIFACT_CONTENT_LEN
    return {"type": "artifact", "artifact_type": "file", "data": data}


_LINE_NUM_RE = re.compile(r"^\s*\d+[→|]\s?", re.MULTILINE)


def _try_extract_artifact(text: str) -> dict[str, Any] | None:
    """Try to parse tool output as an artifact envelope.

    Artifacts are JSON objects with an ``_artifact`` key indicating the type
    (e.g. {"_artifact": "echarts", "option": {...}}).
    Falls back to stripping Read-tool line number prefixes (``  1→``) before retry.
    """
    for candidate in (text, None):
        if candidate is None:
            if '"_artifact"' not in text:
                break
            candidate = _LINE_NUM_RE.sub("", text)
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict) and "_artifact" in parsed:
                artifact_type = parsed.pop("_artifact")
                return {
                    "type": "artifact",
                    "artifact_type": artifact_type,
                    "data": parsed,
                }
        except (json.JSONDecodeError, TypeError):
            continue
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


# ── 会话级转换器 ──────────────────────────────────────────────────────────


class SSEEventConverter:
    """会话级 SSE 事件转换器。

    每个 AgentEngine 实例持有独立的转换器，解决模块级状态在并发会话下的数据串扰问题。
    同时追踪 call_id → tool_name 映射，让 tool_result 事件携带正确的工具名。
    """

    def __init__(self) -> None:
        # call_id → file_path，追踪 Read 调用以在结果返回时生成 file 产物
        self._pending_reads: dict[str, str] = {}
        # call_id → tool_name，追踪工具名以回填 tool_result 事件
        self._tool_names: dict[str, str] = {}

    def convert(self, message: Any) -> list[dict[str, Any]]:
        """Convert an SDK Message to a list of SSE-ready dicts.

        Output conforms to shared/schemas/agent_event.schema.json.
        """
        events: list[dict[str, Any]] = []

        # ── 流式 delta 事件（用于逐 token 流式输出）──────────────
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

        # ── 完整 AssistantMessage（tool_call + 非流式 text 兜底）──
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    events.append({"type": "text", "content": block.text})
                elif isinstance(block, ToolUseBlock):
                    # 记录工具名，供后续 tool_result 回填
                    self._tool_names[block.id] = block.name
                    events.append({
                        "type": "tool_call",
                        "call_id": block.id,
                        "tool": block.name,
                        "input": block.input,
                    })
                    # Read 工具 → 记录 call_id，待结果返回时生成 file 产物
                    if block.name == "Read" and isinstance(block.input, dict):
                        read_path = block.input.get("file_path", "")
                        if read_path:
                            self._pending_reads[block.id] = read_path
                    # Write 工具 → 自动生成产物
                    elif block.name == "Write" and isinstance(block.input, dict):
                        file_path = block.input.get("file_path", "")
                        if file_path:
                            content = block.input.get("content", "")
                            if isinstance(content, str):
                                artifact = _try_extract_artifact(content)
                                if artifact:
                                    events.append(artifact)
                            events.append(_make_file_artifact(file_path, content))
                elif isinstance(block, ThinkingBlock):
                    events.append({"type": "thinking", "content": block.thinking})

            # 中间轮次 token 用量
            usage = getattr(message, "usage", None)
            if usage and isinstance(usage, dict):
                in_tok = usage.get("input_tokens", 0)
                out_tok = usage.get("output_tokens", 0)
                if in_tok or out_tok:
                    usage_evt: dict[str, Any] = {
                        "type": "usage",
                        "input_tokens": in_tok,
                        "output_tokens": out_tok,
                    }
                    model = getattr(message, "model", None)
                    if model:
                        usage_evt["model"] = model
                    events.append(usage_evt)

        # ── TaskStartedMessage：子 Agent / 技能启动 ──────────────
        elif isinstance(message, TaskStartedMessage):
            call_id = message.tool_use_id or message.task_id
            events.append({
                "type": "tool_call",
                "call_id": call_id,
                "tool": f"Agent({message.task_type or 'task'})",
                "input": {"description": message.description},
            })

        # ── TaskProgressMessage：子 Agent / 技能进度 ─────────────
        elif isinstance(message, TaskProgressMessage):
            call_id = message.tool_use_id or message.task_id
            events.append({
                "type": "tool_result",
                "call_id": call_id,
                "tool": message.last_tool_name or "",
                "output": f"[进行中] {message.description}",
            })

        # ── TaskNotificationMessage：工具/技能执行完成通知 ────────
        elif isinstance(message, TaskNotificationMessage):
            call_id = message.tool_use_id or ""
            status = str(message.status) if message.status else "unknown"
            summary = message.summary or ""
            output = f"[{status}] {summary}".strip()
            events.append({
                "type": "tool_result",
                "call_id": call_id,
                "tool": self._tool_names.pop(call_id, ""),
                "output": output[:500],
            })

        # ── UserMessage：工具结果 ────────────────────────────────
        elif isinstance(message, UserMessage):
            handled_by_blocks = False
            if isinstance(message.content, list):
                for block in message.content:
                    if isinstance(block, ToolResultBlock):
                        handled_by_blocks = True
                        content_text = _extract_tool_result_content(block)
                        artifact = _try_extract_artifact(content_text)
                        if artifact:
                            events.append(artifact)
                        # Read 工具结果 → 生成 file 产物
                        pending_path = self._pending_reads.pop(
                            block.tool_use_id, None,
                        )
                        if pending_path and len(content_text) >= _READ_ARTIFACT_MIN_LEN:
                            events.append(
                                _make_file_artifact(pending_path, content_text),
                            )
                        events.append({
                            "type": "tool_result",
                            "call_id": block.tool_use_id,
                            "tool": self._tool_names.pop(
                                block.tool_use_id, "",
                            ),
                            "output": content_text[:500],
                        })

            # 兜底：content 中没有 ToolResultBlock 时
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
                        "tool": self._tool_names.pop(call_id, ""),
                        "output": content_text[:500],
                    })

        # ResultMessage 和普通 SystemMessage 在 agent.py 中直接处理

        return events
