"""GET / DELETE /agent/sessions — session management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from . import OkResponse, error_response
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

    @router.get("/sessions/current", response_model=SessionInfo | None)
    async def get_current_session(
        project_id: str = Query(...),
        _=Depends(verify_local_token),
    ):
        """获取项目的当前（最新）会话。一个项目只对应一个活跃会话。"""
        mapper = _mapper()
        rows = mapper.get_project_sessions(project_id)
        if not rows:
            return None
        # 返回最新的一条（已按 created_at DESC 排序）
        r = rows[0]
        return SessionInfo(
            session_id=r["sdk_session_id"],
            project_id=r["project_id"],
            title=r["title"] or "",
            created_at=r["created_at"] or "",
        )

    @router.delete("/sessions")
    async def delete_session(
        session_id: str = Query(...),
        _=Depends(verify_local_token),
    ):
        mapper = _mapper()
        deleted = mapper.delete(session_id)
        if not deleted:
            return error_response(404, "RESOURCE_NOT_FOUND", "会话不存在")
        logger.info("session_deleted", session_id=session_id)
        return OkResponse(ok=True)

    return router
