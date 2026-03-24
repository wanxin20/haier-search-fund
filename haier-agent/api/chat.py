"""POST /agent/chat — SSE streaming chat endpoint."""

from __future__ import annotations

import json
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.agent import AgentEngine
from ..engine.session import SessionManager
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    project_id: str = "default"
    model: Optional[str] = None
    context: Optional[dict] = Field(default_factory=dict)


def create_chat_router() -> APIRouter:
    router = APIRouter()

    @router.post("/chat")
    async def chat(
        body: ChatRequest,
        request: Request,
        _=Depends(verify_local_token),
    ):
        settings = get_settings()
        session_mgr = SessionManager(settings.db_path)

        # Resolve or create session
        session_id = body.session_id or str(uuid.uuid4())
        session_mgr.ensure_session(session_id, body.project_id)

        engine = AgentEngine(
            settings=settings,
            session_id=session_id,
            project_id=body.project_id,
        )

        async def event_stream():
            try:
                async for event in engine.run(
                    user_message=body.message,
                    model=body.model or settings.default_model,
                    context=body.context or {},
                ):
                    payload = json.dumps(event, ensure_ascii=False)
                    yield f"data: {payload}\n\n"
                # Final done event
                yield f"data: {json.dumps({'type': 'done', 'session_id': session_id})}\n\n"
            except Exception as exc:
                logger.error("chat_stream_error", error=str(exc))
                err = json.dumps(
                    {"type": "error", "message": str(exc)}, ensure_ascii=False
                )
                yield f"data: {err}\n\n"

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Session-Id": session_id,
            },
        )

    return router
