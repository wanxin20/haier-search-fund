"""Reverse-proxy to the cloud API — /api/proxy/**."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request, Response
import httpx

from ..server.security import verify_local_token
from ..config import get_settings
from ..sync.auth import get_api_token, get_refresh_token, store_api_token, store_refresh_token
from ..utils.logger import get_logger

logger = get_logger(__name__)


async def _try_refresh_jwt(client: httpx.AsyncClient, server_url: str) -> str | None:
    """Attempt to refresh the cloud JWT using the stored refresh token.

    Returns the new access token on success, or None on failure.
    """
    refresh_token = get_refresh_token()
    if not refresh_token:
        logger.warning("proxy_refresh_no_token")
        return None

    try:
        resp = await client.post(
            f"{server_url}/api/auth/refresh",
            json={"refresh_token": refresh_token},
        )
    except httpx.RequestError as exc:
        logger.error("proxy_refresh_error", error=str(exc))
        return None

    if resp.status_code != 200:
        logger.warning("proxy_refresh_failed", status=resp.status_code)
        return None

    data = resp.json()
    new_access = data.get("access_token")
    new_refresh = data.get("refresh_token")

    if new_access:
        store_api_token(new_access)
    if new_refresh:
        store_refresh_token(new_refresh)

    logger.info("proxy_jwt_refreshed")
    return new_access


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

        # Forward headers — strip hop-by-hop and browser's local auth token
        skip = {"host", "connection", "transfer-encoding", "authorization"}
        headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in skip
        }

        # Inject cloud JWT
        cloud_token = get_api_token()
        if cloud_token:
            headers["authorization"] = f"Bearer {cloud_token}"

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
                    content=json.dumps({"error": str(exc)}),
                    status_code=502,
                    media_type="application/json",
                )

            # Auto-refresh on 401: try once with a new JWT
            if resp.status_code == 401:
                new_token = await _try_refresh_jwt(client, settings.server_url)
                if new_token:
                    headers["authorization"] = f"Bearer {new_token}"
                    try:
                        resp = await client.request(
                            method=request.method,
                            url=target_url,
                            headers=headers,
                            content=body,
                        )
                    except httpx.RequestError as exc:
                        logger.error("proxy_retry_error", url=target_url, error=str(exc))
                        return Response(
                            content=json.dumps({"error": str(exc)}),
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
