"""External skill HTTP caller (Phase 2).

Calls a remote HTTP endpoint to execute a skill, passing the input payload
as JSON and returning the text result.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import httpx

from ..utils.logger import get_logger

logger = get_logger(__name__)

# Blocked URL schemes and IP ranges (SSRF protection)
_BLOCKED_SCHEMES = {"file", "ftp", "gopher", "data"}
_BLOCKED_HOSTS = {"169.254.169.254", "metadata.google.internal"}


def _validate_url(url: str) -> None:
    """Raise RuntimeError if the URL targets a blocked scheme or host."""
    parsed = urlparse(url)
    if parsed.scheme.lower() in _BLOCKED_SCHEMES:
        raise RuntimeError(f"不允许的 URL scheme: {parsed.scheme}")
    if not parsed.hostname:
        raise RuntimeError("无效的 URL: 缺少主机名")
    host = parsed.hostname.lower()
    if host in _BLOCKED_HOSTS:
        raise RuntimeError(f"不允许访问的地址: {host}")
    # Block link-local and loopback for cloud metadata protection
    if host.startswith("169.254.") or host == "127.0.0.1" or host == "::1":
        raise RuntimeError(f"不允许访问内部地址: {host}")


async def call_external_skill(
    url: str,
    input_data: dict[str, Any],
    timeout: float = 15.0,
    headers: dict[str, str] | None = None,
) -> str:
    """POST *input_data* as JSON to *url* and return the response text.

    Raises ``RuntimeError`` on HTTP or network failures.
    """
    _validate_url(url)

    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)

    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            resp = await client.post(url, json=input_data, headers=req_headers)
        except httpx.RequestError as exc:
            logger.error("external_skill_network_error", url=url, error=str(exc))
            raise RuntimeError(f"外部技能调用失败 (网络错误): {exc}") from exc

        if resp.status_code >= 400:
            logger.error(
                "external_skill_http_error",
                url=url,
                status=resp.status_code,
                body=resp.text[:300],
            )
            raise RuntimeError(
                f"外部技能返回错误 (HTTP {resp.status_code}): {resp.text[:200]}"
            )

        return resp.text
