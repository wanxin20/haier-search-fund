"""Cloud API client wrapper — handles auth headers and base URL."""

from __future__ import annotations

from typing import Any

import httpx

from ..config import AppSettings
from .auth import get_api_token
from ..utils.logger import get_logger

logger = get_logger(__name__)


class CloudClient:
    """Async HTTP client for the Haier Agent cloud API."""

    def __init__(self, settings: AppSettings):
        self.base_url = settings.server_url.rstrip("/")
        self._timeout = 15.0

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        token = get_api_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(url, headers=self._headers(), params=params)
            resp.raise_for_status()
            return resp.json()

    async def post(self, path: str, payload: dict[str, Any]) -> Any:
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            return resp.json()

    async def put(self, path: str, payload: dict[str, Any]) -> Any:
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.put(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            return resp.json()

    async def delete(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.delete(url, headers=self._headers(), params=params)
            resp.raise_for_status()
            return resp.json()
