"""Scan SKILL.md instruction skills from ~/.gos-agent/engine/skills/."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ..config import get_engine_dir
from ..utils.frontmatter import parse_frontmatter
from ..utils.logger import get_logger

logger = get_logger(__name__)

_CLAUDE_SKILLS_DIR = get_engine_dir() / "skills"
SKILL_MD_FILENAME = "SKILL.md"

# TTL cache for scan results
_cache: list[dict[str, Any]] | None = None
_cache_time: float = 0.0
_CACHE_TTL = 30.0  # seconds


def load_skill_md(skill_dir: Path) -> dict[str, Any] | None:
    """Read SKILL.md frontmatter and return a manifest-like dict."""
    skill_md_path = skill_dir / SKILL_MD_FILENAME
    if not skill_md_path.is_file():
        return None
    try:
        # Only read first 2KB — frontmatter is always at the top
        with open(skill_md_path, "r", encoding="utf-8") as f:
            header = f.read(2048)
    except OSError as exc:
        logger.warning("skill_md_read_error", path=str(skill_md_path), error=str(exc))
        return None

    fm, _ = parse_frontmatter(header)

    name = fm.get("name", "")
    description = fm.get("description", "")
    if not name or not description:
        logger.warning("skill_md_missing_fields", path=str(skill_md_path))
        return None

    return {
        "name": name,
        "slug": skill_dir.name,
        "version": fm.get("version", "0.0.0"),
        "description": description,
        "type": "skill",
        "enabled": True,
        "_dir": str(skill_dir),
    }


def scan_claude_skills_dir(*, force: bool = False) -> list[dict[str, Any]]:
    """Scan engine/skills/ for user-level SKILL.md skills.

    Results are cached for 30 seconds to avoid repeated disk I/O.
    """
    global _cache, _cache_time

    now = time.monotonic()
    if not force and _cache is not None and (now - _cache_time) < _CACHE_TTL:
        return _cache

    if not _CLAUDE_SKILLS_DIR.is_dir():
        _cache = []
        _cache_time = now
        return _cache

    manifests: list[dict[str, Any]] = []
    for child in sorted(_CLAUDE_SKILLS_DIR.iterdir()):
        if not child.is_dir():
            continue
        resolved = child.resolve() if child.is_symlink() else child
        if not resolved.is_dir():
            continue
        manifest = load_skill_md(resolved)
        if manifest is not None:
            manifests.append(manifest)

    _cache = manifests
    _cache_time = now
    logger.info("skills_scanned", count=len(manifests))
    return manifests
