"""Cloud API client wrapper — handles auth headers and base URL."""

from __future__ import annotations

from typing import Any

import httpx

from ..config import AppSettings
from .auth import get_api_token
from ..utils.logger import get_logger

logger = get_logger(__name__)


class CloudClient:
    """Async HTTP client for the Haier Agent cloud API.

    Uses a persistent httpx.AsyncClient for connection pooling.
    Call close() on shutdown to release resources.
    """

    def __init__(self, settings: AppSettings):
        self.base_url = settings.server_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=15.0)

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        token = get_api_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if extra:
            headers.update(extra)
        return headers

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        resp = await self._client.get(url, headers=self._headers(), params=params)
        resp.raise_for_status()
        return resp.json()

    async def post(
        self,
        path: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> Any:
        url = f"{self.base_url}{path}"
        resp = await self._client.post(
            url, headers=self._headers(headers), json=payload
        )
        resp.raise_for_status()
        return resp.json()

    async def put(self, path: str, payload: dict[str, Any]) -> Any:
        url = f"{self.base_url}{path}"
        resp = await self._client.put(url, headers=self._headers(), json=payload)
        resp.raise_for_status()
        return resp.json()

    async def delete(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        resp = await self._client.delete(url, headers=self._headers(), params=params)
        resp.raise_for_status()
        return resp.json()

    async def close(self) -> None:
        """Close the persistent HTTP client. Call on app shutdown."""
        await self._client.aclose()
