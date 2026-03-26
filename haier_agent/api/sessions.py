"""GET / DELETE /agent/sessions — session management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from . import OkResponse
from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.session import SessionMapper
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SessionInfo(BaseModel):
    session_id: str
    project_id: str
    title: str
    created_at: str


def create_sessions_router() -> APIRouter:
    router = APIRouter()

    def _mapper() -> SessionMapper:
        settings = get_settings()
        return SessionMapper(settings.db_path, settings.sdk_cwd)

    @router.get("/sessions", response_model=list[SessionInfo])
    async def list_sessions(
        project_id: str = Query("default"),
        _=Depends(verify_local_token),
    ) -> list[SessionInfo]:
        mapper = _mapper()
        rows = mapper.get_project_sessions(project_id)
        return [
            SessionInfo(
                session_id=r["sdk_session_id"],
                project_id=r["project_id"],
                title=r["title"] or "",
                created_at=r["created_at"] or "",
            )
            for r in rows
        ]

    @router.delete("/sessions", response_model=OkResponse)
    async def delete_session(
        session_id: str = Query(...),
        _=Depends(verify_local_token),
    ) -> OkResponse:
        mapper = _mapper()
        deleted = mapper.delete(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="会话不存在")
        logger.info("session_deleted", session_id=session_id)
        return OkResponse(ok=True)

    return router
