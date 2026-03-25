"""Tests for engine/events.py — SSE event conversion conforming to agent_event.schema.json."""

import json

from claude_agent_sdk.types import (
    AssistantMessage,
    TextBlock,
    ToolUseBlock,
    ThinkingBlock,
    ToolResultBlock,
)

from haier_agent.engine.events import message_to_sse_events, _try_extract_artifact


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


# ── message_to_sse_events ──

def _make_assistant(*blocks) -> AssistantMessage:
    """Helper to create an AssistantMessage with given content blocks."""
    return AssistantMessage(content=list(blocks), model="test")


class TestMessageToSseEvents:
    def test_text_block(self):
        msg = _make_assistant(TextBlock(text="hello"))
        events = message_to_sse_events(msg)
        assert len(events) == 1
        assert events[0] == {"type": "text", "content": "hello"}

    def test_thinking_block(self):
        msg = _make_assistant(ThinkingBlock(thinking="let me think...", signature="sig"))
        events = message_to_sse_events(msg)
        assert len(events) == 1
        assert events[0] == {"type": "thinking", "content": "let me think..."}

    def test_tool_call_block(self):
        msg = _make_assistant(
            ToolUseBlock(id="call_1", name="search_knowledge", input={"query": "test"})
        )
        events = message_to_sse_events(msg)
        assert len(events) == 1
        assert events[0] == {
            "type": "tool_call",
            "call_id": "call_1",
            "tool": "search_knowledge",
            "input": {"query": "test"},
        }

    def test_tool_result_with_artifact(self):
        artifact_json = json.dumps({"_artifact": "echarts", "option": {"title": {"text": "Chart"}}})
        msg = _make_assistant(
            ToolUseBlock(id="call_1", name="generate_chart", input={}),
            ToolResultBlock(tool_use_id="call_1", content=artifact_json),
        )
        events = message_to_sse_events(msg)
        assert len(events) == 3
        assert events[0]["type"] == "tool_call"
        assert events[1]["type"] == "artifact"
        assert events[1]["artifact_type"] == "echarts"
        assert events[2]["type"] == "tool_result"
        assert events[2]["call_id"] == "call_1"
        assert events[2]["tool"] == "generate_chart"

    def test_tool_result_without_artifact(self):
        msg = _make_assistant(
            ToolUseBlock(id="call_1", name="search_knowledge", input={}),
            ToolResultBlock(tool_use_id="call_1", content="some search results"),
        )
        events = message_to_sse_events(msg)
        assert len(events) == 2
        assert events[1]["type"] == "tool_result"
        assert events[1]["output"] == "some search results"

    def test_tool_result_output_truncated_to_500(self):
        long_output = "x" * 1000
        msg = _make_assistant(
            ToolResultBlock(tool_use_id="call_1", content=long_output),
        )
        events = message_to_sse_events(msg)
        assert len(events) == 1
        assert len(events[0]["output"]) == 500

    def test_tool_result_list_content(self):
        msg = _make_assistant(
            ToolResultBlock(tool_use_id="call_1", content=[{"type": "text", "text": "hi"}]),
        )
        events = message_to_sse_events(msg)
        assert events[0]["type"] == "tool_result"
        assert '"text"' in events[0]["output"]

    def test_mixed_blocks(self):
        msg = _make_assistant(
            ThinkingBlock(thinking="hmm", signature="s"),
            TextBlock(text="Here is the answer"),
            ToolUseBlock(id="c1", name="tool_a", input={"x": 1}),
            ToolResultBlock(tool_use_id="c1", content="done"),
        )
        events = message_to_sse_events(msg)
        types = [e["type"] for e in events]
        assert types == ["thinking", "text", "tool_call", "tool_result"]

    def test_unknown_message_type_returns_empty(self):
        events = message_to_sse_events("not a real message")
        assert events == []

    def test_empty_assistant_message(self):
        msg = _make_assistant()
        events = message_to_sse_events(msg)
        assert events == []
