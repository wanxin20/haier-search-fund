"""Local Bearer Token generation and verification."""

import logging
import secrets
import time

from fastapi import Request, HTTPException

from ..config import get_settings

logger = logging.getLogger(__name__)

_TOKEN_TTL = 3600 * 24  # 24 hours

_local_token: str = ""
_token_created: float = 0.0


def generate_local_token() -> str:
    """Generate a fresh local bearer token and store it in module state."""
    global _local_token, _token_created
    _local_token = secrets.token_urlsafe(32)
    _token_created = time.time()
    if get_settings().dev:
        logger.warning("DEV MODE ACTIVE — authentication is disabled (HAIER_DEV=1)")
    return _local_token


def get_local_token() -> str:
    """Return the current local token (for injection into HTML)."""
    return _local_token


def _is_token_expired() -> bool:
    """Return True if the current token is older than _TOKEN_TTL seconds."""
    return time.time() - _token_created > _TOKEN_TTL


def verify_local_token(request: Request) -> None:
    """FastAPI dependency — verify the Bearer token on every protected route.

    In dev mode (HAIER_DEV=1), authentication is skipped so Vite dev server
    (which cannot inject the token) can call the API directly.
    """
    if get_settings().dev:
        return
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    presented = auth[7:]
    if not secrets.compare_digest(presented, _local_token):
        raise HTTPException(status_code=401, detail="Unauthorized")
    if _is_token_expired():
        raise HTTPException(status_code=401, detail="Token expired")


def verify_local_token_ignore_expiry(request: Request) -> None:
    """FastAPI dependency — verify the Bearer token but allow expired tokens.

    Used by the token refresh endpoint so that clients with an expired token
    can still obtain a new one (avoids the chicken-and-egg problem).
    """
    if get_settings().dev:
        return
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    presented = auth[7:]
    if not secrets.compare_digest(presented, _local_token):
        raise HTTPException(status_code=401, detail="Unauthorized")
