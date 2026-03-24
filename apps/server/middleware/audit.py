"""Audit logging middleware -- auto-logs write operations (POST/PUT/PATCH/DELETE)."""

import json
import logging
from uuid import UUID

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from apps.server.db.session import async_session_factory
from apps.server.models.audit import AuditLog
from apps.server.middleware.auth import verify_token

logger = logging.getLogger(__name__)

_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class AuditMiddleware(BaseHTTPMiddleware):
    """Automatically records audit log entries for mutating API requests."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)

        if request.method not in _WRITE_METHODS:
            return response

        # Only audit /api/ routes
        if not request.url.path.startswith("/api/"):
            return response

        # Best-effort: don't let audit failures break the request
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
                payload = verify_token(auth_header[7:], expected_type="access")
                user_id = payload.get("sub")
            except Exception:
                pass

        # Derive resource info from the URL path
        parts = request.url.path.strip("/").split("/")
        resource_type = parts[1] if len(parts) > 1 else "unknown"
        resource_id = parts[2] if len(parts) > 2 else None

        log = AuditLog(
            user_id=UUID(user_id) if user_id else None,
            action=request.method,
            resource_type=resource_type,
            resource_id=resource_id,
            detail={"path": request.url.path, "status": response.status_code},
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )

        async with async_session_factory() as session:
            session.add(log)
            await session.commit()
