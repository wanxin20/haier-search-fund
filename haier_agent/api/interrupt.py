"""POST /agent/interrupt — interrupt a running agent inference."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..server.security import verify_local_token
from ..engine.agent import AgentEngine
from ..utils.logger import get_logger

logger = get_logger(__name__)


class InterruptRequest(BaseModel):
    session_id: str


class InterruptResponse(BaseModel):
    ok: bool
    message: str


def create_interrupt_router() -> APIRouter:
    router = APIRouter()

    @router.post("/interrupt", response_model=InterruptResponse)
    async def interrupt(
        body: InterruptRequest,
        _=Depends(verify_local_token),
    ):
        cancelled = await AgentEngine.cancel(body.session_id)
        if cancelled:
            logger.info("session_interrupted", session_id=body.session_id)
            return InterruptResponse(ok=True, message="推理已中断")
        return InterruptResponse(ok=False, message="该会话无正在进行的推理")

    return router
