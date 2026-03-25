"""Reverse-proxy to the cloud API — /api/proxy/**."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
import httpx

from ..server.security import verify_local_token
from ..config import get_settings
from ..utils.logger import get_logger

logger = get_logger(__name__)


def create_proxy_router() -> APIRouter:
    router = APIRouter()

    @router.api_route(
        "/{path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    )
    async def proxy(
        path: str,
        request: Request,
        _=Depends(verify_local_token),
    ):
        settings = get_settings()
        target_url = f"{settings.server_url}/{path}"

        # Forward query params
        if request.url.query:
            target_url += f"?{request.url.query}"

        # Forward headers (skip hop-by-hop)
        skip = {"host", "connection", "transfer-encoding"}
        headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in skip
        }

        body = await request.body()

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.request(
                    method=request.method,
                    url=target_url,
                    headers=headers,
                    content=body,
                )
            except httpx.RequestError as exc:
                logger.error("proxy_error", url=target_url, error=str(exc))
                return Response(
                    content=f'{{"error": "{exc}"}}',
                    status_code=502,
                    media_type="application/json",
                )

        return Response(
            content=resp.content,
            status_code=resp.status_code,
            headers=dict(resp.headers),
            media_type=resp.headers.get("content-type"),
        )

    return router
