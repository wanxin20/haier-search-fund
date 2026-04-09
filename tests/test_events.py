"""Tests for engine/events.py — SSE event conversion conforming to agent_event.schema.json."""

import json

from claude_agent_sdk.types import (
    AssistantMessage,
    TextBlock,
    ToolUseBlock,
    ThinkingBlock,
    ToolResultBlock,
)

from haier_agent.engine.events import SSEEventConverter, _try_extract_artifact


# ── _try_extract_artifact ──

class TestTryExtractArtifact:
    def test_echarts_artifact(self):
        text = json.dumps({"_artifact": "echarts", "option": {"title": {"text": "test"}}})
        result = _try_extract_artifact(text)
        assert result is not None
        assert result["type"] == "artifact"
        assert result["artifact_type"] == "echarts"
        assert "option" in result["data"]
        assert "_artifact" not in result["data"]

    def test_mermaid_artifact(self):
        text = json.dumps({"_artifact": "mermaid", "code": "graph TD; A-->B"})
        result = _try_extract_artifact(text)
        assert result is not None
        assert result["artifact_type"] == "mermaid"
        assert result["data"]["code"] == "graph TD; A-->B"

    def test_plain_text_returns_none(self):
        assert _try_extract_artifact("just plain text") is None

    def test_json_without_artifact_key_returns_none(self):
        assert _try_extract_artifact('{"key": "value"}') is None

    def test_empty_string_returns_none(self):
        assert _try_extract_artifact("") is None

    def test_invalid_json_returns_none(self):
        assert _try_extract_artifact("{broken json") is None


# ── SSEEventConverter ──

def _make_assistant(*blocks) -> AssistantMessage:
    """Helper to create an AssistantMessage with given content blocks."""
    return AssistantMessage(content=list(blocks), model="test")


def _convert(message) -> list[dict]:
    """Helper: create a fresh converter and convert one message."""
    return SSEEventConverter().convert(message)


class TestSSEEventConverter:
    def test_text_block(self):
        msg = _make_assistant(TextBlock(text="hello"))
        events = _convert(msg)
        assert len(events) == 1
        assert events[0] == {"type": "text", "content": "hello"}

    def test_thinking_block(self):
        msg = _make_assistant(ThinkingBlock(thinking="let me think...", signature="sig"))
        events = _convert(msg)
        assert len(events) == 1
        assert events[0] == {"type": "thinking", "content": "let me think..."}

    def test_tool_call_block(self):
        msg = _make_assistant(
            ToolUseBlock(id="call_1", name="search_knowledge", input={"query": "test"})
        )
        events = _convert(msg)
        assert len(events) == 1
        assert events[0] == {
            "type": "tool_call",
            "call_id": "call_1",
            "tool": "search_knowledge",
            "input": {"query": "test"},
        }

    def test_tool_result_with_artifact(self):
        """tool_call 后跟 tool_result 包含 artifact：tool_result 应携带正确的 tool 名。"""
        artifact_json = json.dumps({"_artifact": "echarts", "option": {"title": {"text": "Chart"}}})
        converter = SSEEventConverter()
        # 先处理 AssistantMessage（注册 tool_call）
        call_events = converter.convert(
            _make_assistant(
                ToolUseBlock(id="call_1", name="generate_chart", input={}),
            )
        )
        # 再处理 UserMessage（tool_result）
        from claude_agent_sdk.types import UserMessage
        result_events = converter.convert(
            UserMessage(content=[ToolResultBlock(tool_use_id="call_1", content=artifact_json)])
        )
        assert call_events[0]["type"] == "tool_call"
        assert any(e["type"] == "artifact" and e["artifact_type"] == "echarts" for e in result_events)
        tool_result = [e for e in result_events if e["type"] == "tool_result"][0]
        assert tool_result["call_id"] == "call_1"
        assert tool_result["tool"] == "generate_chart"

    def test_tool_result_without_artifact(self):
        converter = SSEEventConverter()
        converter.convert(
            _make_assistant(
                ToolUseBlock(id="call_1", name="search_knowledge", input={}),
            )
        )
        from claude_agent_sdk.types import UserMessage
        events = converter.convert(
            UserMessage(content=[ToolResultBlock(tool_use_id="call_1", content="some search results")])
        )
        assert len(events) == 1
        assert events[0]["type"] == "tool_result"
        assert events[0]["output"] == "some search results"
        assert events[0]["tool"] == "search_knowledge"

    def test_tool_result_output_truncated_to_500(self):
        long_output = "x" * 1000
        from claude_agent_sdk.types import UserMessage
        events = _convert(
            UserMessage(content=[ToolResultBlock(tool_use_id="call_1", content=long_output)])
        )
        assert len(events) == 1
        assert len(events[0]["output"]) == 500

    def test_tool_result_list_content(self):
        from claude_agent_sdk.types import UserMessage
        events = _convert(
            UserMessage(content=[ToolResultBlock(tool_use_id="call_1", content=[{"type": "text", "text": "hi"}])])
        )
        assert events[0]["type"] == "tool_result"
        assert '"text"' in events[0]["output"]

    def test_mixed_blocks(self):
        """AssistantMessage 中混合多种 block 的顺序正确。"""
        converter = SSEEventConverter()
        msg = _make_assistant(
            ThinkingBlock(thinking="hmm", signature="s"),
            TextBlock(text="Here is the answer"),
            ToolUseBlock(id="c1", name="tool_a", input={"x": 1}),
        )
        events = converter.convert(msg)
        types = [e["type"] for e in events]
        assert types == ["thinking", "text", "tool_call"]

        from claude_agent_sdk.types import UserMessage
        result_events = converter.convert(
            UserMessage(content=[ToolResultBlock(tool_use_id="c1", content="done")])
        )
        assert result_events[0]["type"] == "tool_result"
        assert result_events[0]["tool"] == "tool_a"

    def test_unknown_message_type_returns_empty(self):
        events = _convert("not a real message")
        assert events == []

    def test_empty_assistant_message(self):
        msg = _make_assistant()
        events = _convert(msg)
        assert events == []

    def test_tool_name_tracking_across_messages(self):
        """工具名追踪：tool_call 在 AssistantMessage，tool_result 在 UserMessage。"""
        converter = SSEEventConverter()
        converter.convert(
            _make_assistant(ToolUseBlock(id="c1", name="WebSearch", input={"query": "test"}))
        )
        from claude_agent_sdk.types import UserMessage
        events = converter.convert(
            UserMessage(content=[ToolResultBlock(tool_use_id="c1", content="results")])
        )
        assert events[0]["tool"] == "WebSearch"
