"""Audit logging middleware -- auto-logs write operations (POST/PUT/PATCH/DELETE)."""

import logging
from uuid import UUID

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from apps.server.db.session import async_session_factory
from apps.server.middleware.auth import verify_token
from apps.server.models.audit import AuditLog
from apps.server.utils.request import get_client_ip, get_user_agent

logger = logging.getLogger(__name__)

_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# 已有显式审计的路径前缀，中间件不再重复记录
_SKIP_PATHS = {
    "/api/auth/login",
    "/api/auth/logout",
}


class AuditMiddleware(BaseHTTPMiddleware):
    """Automatically records audit log entries for mutating API requests."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)

        if request.method not in _WRITE_METHODS:
            return response

        if not request.url.path.startswith("/api/"):
            return response

        # 已有显式审计的路径不重复记录
        if request.url.path in _SKIP_PATHS:
            return response

        try:
            await self._record(request, response)
        except Exception:
            logger.exception("Failed to record audit log")

        return response

    async def _record(self, request: Request, response: Response) -> None:
        user_id: str | None = None
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            try:
                payload = await verify_token(auth_header[7:], expected_type="access")
                user_id = payload.sub
            except Exception:
                pass

        # 从 URL 路径提取资源信息：/api/{resource_type}/{resource_id}/...
        parts = request.url.path.strip("/").split("/")
        resource_type = parts[1] if len(parts) > 1 else "unknown"
        # 第 3 段仅当看起来像 UUID 或纯数字时才作为 resource_id
        raw_id = parts[2] if len(parts) > 2 else None
        resource_id = raw_id if raw_id and _looks_like_id(raw_id) else None

        log = AuditLog(
            user_id=UUID(user_id) if user_id else None,
            action=request.method,
            resource_type=resource_type,
            resource_id=resource_id,
            detail={"path": request.url.path, "status": response.status_code},
            ip_address=get_client_ip(request),
            user_agent=get_user_agent(request),
        )

        async with async_session_factory() as session:
            session.add(log)
            await session.commit()


_HEX_CHARS = frozenset("0123456789abcdefABCDEF")


def _looks_like_id(segment: str) -> bool:
    """判断 URL 片段是否为资源 ID（UUID 或纯数字），排除动作关键词如 login/register。"""
    if segment.isdigit():
        return True
    # UUID 格式：8-4-4-4-12 hex
    parts = segment.split("-")
    if len(parts) == 5:
        return all(len(p) > 0 and all(c in _HEX_CHARS for c in p) for p in parts)
    return False
