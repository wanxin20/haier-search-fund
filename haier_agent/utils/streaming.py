"""SSE (Server-Sent Events) utility functions."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator


def sse_encode(data: dict[str, Any], event: str | None = None) -> str:
    """Encode a dict as an SSE text frame.

    Returns a string like::

        event: text_delta
        data: {"content": "hello"}
        \\n
    """
    lines: list[str] = []
    if event:
        lines.append(f"event: {event}")
    lines.append(f"data: {json.dumps(data, ensure_ascii=False)}")
    lines.append("")
    lines.append("")  # trailing blank line = end of frame
    return "\n".join(lines)


async def wrap_as_sse(
    events: AsyncIterator[dict[str, Any]],
) -> AsyncIterator[str]:
    """Wrap an async iterator of dicts into SSE-formatted strings."""
    async for event in events:
        event_type = event.get("type")
        yield sse_encode(event, event=event_type)


def sse_comment(text: str) -> str:
    """Format an SSE comment (keep-alive ping, etc.)."""
    return f": {text}\n\n"
