"""SSE (Server-Sent Events) utility functions."""

from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterator, Awaitable, Callable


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


async def sse_stream_with_heartbeat(
    source: AsyncIterator[dict[str, Any]],
    heartbeat_interval: int = 15,
    on_event: Callable[[dict[str, Any]], Awaitable[None] | None] | None = None,
    error_code: str = "STREAM_ERROR",
) -> AsyncIterator[str]:
    """将异步事件生成器包装为带 heartbeat 的 SSE 流。

    通过 asyncio.Queue 解耦事件生成和消费，超时发送 keepalive；
    最终 yield `{"type": "done"}` 帧。
    捕获 source 异常时转成 SSE error 事件发出（不让连接假死）。

    on_event: 可选的事件过滤/校验回调（如 dev 模式 schema 校验）。
    """
    _SENTINEL = object()
    queue: asyncio.Queue = asyncio.Queue()

    async def _producer():
        try:
            async for event in source:
                await queue.put(event)
        finally:
            await queue.put(_SENTINEL)

    task = asyncio.create_task(_producer())
    try:
        while True:
            try:
                item = await asyncio.wait_for(queue.get(), timeout=heartbeat_interval)
            except asyncio.TimeoutError:
                yield sse_comment("keepalive")
                continue
            if item is _SENTINEL:
                break
            if on_event is not None:
                result = on_event(item)
                if asyncio.iscoroutine(result):
                    await result
            yield sse_encode(item)
    except Exception as exc:
        yield sse_encode({"type": "error", "message": str(exc), "code": error_code})
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    yield sse_encode({"type": "done"})
