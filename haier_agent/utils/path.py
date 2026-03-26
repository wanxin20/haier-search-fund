"""Path security utilities."""

from __future__ import annotations

from pathlib import Path


class PathTraversalError(Exception):
    """Raised when a resolved path escapes the base directory."""


def safe_resolve(base: Path, rel: str) -> Path:
    """Resolve *rel* under *base* and ensure it doesn't escape.

    Raises PathTraversalError if the resolved path escapes the base directory.
    Callers are responsible for converting this to an appropriate HTTP response.
    """
    base_resolved = str(base.resolve())
    resolved = (base / rel).resolve()
    if not str(resolved).startswith(base_resolved):
        raise PathTraversalError("路径越界")
    return resolved
