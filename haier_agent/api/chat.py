"""POST /agent/chat — SSE streaming chat endpoint."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.agent import AgentEngine
from ..errors import SessionNotFoundError
from ..utils.logger import get_logger
from ..utils.schema_validator import validate_sse_event
from ..utils.streaming import sse_encode, sse_comment

HEARTBEAT_INTERVAL = 15  # seconds

logger = get_logger(__name__)


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    project_id: str = "default"
    user_id: str = ""
    model: str | None = None
    context: dict | None = Field(default_factory=dict)


def create_chat_router() -> APIRouter:
    router = APIRouter()

    @router.post("/chat")
    async def chat(
        body: ChatRequest,
        request: Request,
        _=Depends(verify_local_token),
    ):
        settings = get_settings()

        engine = AgentEngine(
            settings=settings,
            session_id=body.session_id or "",
            project_id=body.project_id,
            user_id=body.user_id,
        )

        # engine.session_id is either the provided ID or a generated UUID
        # The frontend can use this immediately for /interrupt calls
        correlation_id = engine.session_id

        dev_mode = settings.dev

        async def event_stream():
            try:
                stream = engine.run(
                    user_message=body.message,
                    model=body.model or settings.default_model,
                    context=body.context or {},
                )
                # Use a queue to decouple the engine stream from heartbeat timing.
                # asyncio.wait_for would cancel __anext__ on timeout, corrupting the generator.
                _SENTINEL = object()
                queue: asyncio.Queue[dict | object] = asyncio.Queue()

                async def _producer():
                    try:
                        async for event in stream:
                            await queue.put(event)
                    finally:
                        await queue.put(_SENTINEL)

                producer_task = asyncio.create_task(_producer())
                try:
                    while True:
                        try:
                            item = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_INTERVAL)
                        except asyncio.TimeoutError:
                            yield sse_comment("keepalive")
                            continue
                        if item is _SENTINEL:
                            break
                        event = item  # type: dict
                        if dev_mode:
                            errors = validate_sse_event(event)  # type: ignore[arg-type]
                            if errors:
                                logger.warning("sse_schema_violation", errors=errors, event_type=event.get("type"))  # type: ignore[union-attr]
                        yield sse_encode(event)  # type: ignore[arg-type]
                finally:
                    producer_task.cancel()
                    try:
                        await producer_task
                    except asyncio.CancelledError:
                        pass
                # Contract: done event has no extra fields
                yield sse_encode({"type": "done"})
            except SessionNotFoundError as exc:
                logger.error("chat_stream_error", error=str(exc), code="SESSION_NOT_FOUND")
                yield sse_encode({"type": "error", "message": str(exc), "code": "SESSION_NOT_FOUND"})
            except Exception as exc:
                logger.error("chat_stream_error", error=str(exc), code="AGENT_ERROR")
                yield sse_encode({"type": "error", "message": str(exc), "code": "AGENT_ERROR"})

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Session-Id": correlation_id,
            },
        )

    return router
