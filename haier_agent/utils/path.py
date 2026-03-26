"""Path security utilities."""

from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException


def safe_resolve(base: Path, rel: str) -> Path:
    """Resolve *rel* under *base* and ensure it doesn't escape."""
    base_resolved = str(base.resolve())
    resolved = (base / rel).resolve()
    if not str(resolved).startswith(base_resolved):
        raise HTTPException(status_code=403, detail="路径越界")
    return resolved
