from haier_agent.utils.schema_validator import validate_sse_event


def test_valid_text_event():
    # Schema requires 'content', not 'text'
    errors = validate_sse_event({"type": "text", "content": "hello"})
    assert errors == []


def test_valid_done_event():
    errors = validate_sse_event({"type": "done"})
    assert errors == []


def test_missing_type():
    errors = validate_sse_event({"content": "no type"})
    assert len(errors) > 0
    assert "Missing 'type'" in errors[0]


def test_text_event_missing_content_field():
    # 'text' events require 'content' per the schema
    errors = validate_sse_event({"type": "text"})
    assert any("missing required field 'content'" in e for e in errors)


def test_error_event_needs_code_and_message():
    errors = validate_sse_event({"type": "error", "message": "fail"})
    assert any("'code'" in e for e in errors)


def test_unknown_type():
    errors = validate_sse_event({"type": "bogus_type"})
    assert any("Unknown event type" in e for e in errors)


def test_valid_thinking_event():
    errors = validate_sse_event({"type": "thinking", "content": "reasoning..."})
    assert errors == []


def test_valid_tool_call_event():
    errors = validate_sse_event(
        {"type": "tool_call", "call_id": "toolu_01", "tool": "search", "input": {}}
    )
    assert errors == []


def test_tool_call_missing_input():
    errors = validate_sse_event(
        {"type": "tool_call", "call_id": "toolu_01", "tool": "search"}
    )
    assert any("'input'" in e for e in errors)


def test_valid_session_event():
    errors = validate_sse_event({"type": "session", "session_id": "abc123"})
    assert errors == []


def test_valid_usage_event():
    errors = validate_sse_event(
        {"type": "usage", "input_tokens": 100, "output_tokens": 50}
    )
    assert errors == []


def test_valid_error_event():
    errors = validate_sse_event(
        {"type": "error", "message": "something failed", "code": "AGENT_ERROR"}
    )
    assert errors == []
