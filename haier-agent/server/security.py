"""Local Bearer Token generation and verification."""

import secrets

from fastapi import Request, HTTPException

_local_token: str = ""


def generate_local_token() -> str:
    """Generate a fresh local bearer token and store it in module state."""
    global _local_token
    _local_token = secrets.token_urlsafe(32)
    return _local_token


def get_local_token() -> str:
    """Return the current local token (for injection into HTML)."""
    return _local_token


def verify_local_token(request: Request) -> None:
    """FastAPI dependency — verify the Bearer token on every protected route."""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or auth[7:] != _local_token:
        raise HTTPException(status_code=401, detail="Unauthorized")
