"""Tests for SSE keepalive heartbeat via sse_comment."""

from haier_agent.utils.streaming import sse_comment


def test_sse_comment_format():
    result = sse_comment("keepalive")
    assert result == ": keepalive\n\n"


def test_sse_comment_empty():
    result = sse_comment("")
    assert result == ": \n\n"
