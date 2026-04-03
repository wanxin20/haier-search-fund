"""Scan SKILL.md instruction skills from ~/.haier-agent/engine/skills/."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from ..config import get_engine_dir
from ..utils.logger import get_logger

logger = get_logger(__name__)

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_CLAUDE_SKILLS_DIR = get_engine_dir() / "skills"

# TTL cache for scan results
_cache: list[dict[str, Any]] | None = None
_cache_time: float = 0.0
_CACHE_TTL = 30.0  # seconds


def _strip_quotes(s: str) -> str:
    """Remove surrounding quotes from a YAML value."""
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        return s[1:-1]
    return s


def _parse_frontmatter(raw: str) -> dict[str, str]:
    """Extract YAML frontmatter from a SKILL.md header.

    Uses simple key: value parsing to avoid a PyYAML dependency.
    Handles quoted values and values containing colons.
    """
    m = _FRONTMATTER_RE.match(raw)
    if not m:
        return {}

    fm: dict[str, str] = {}
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # Only split on FIRST colon (handles values with colons like URLs)
        colon = line.find(":")
        if colon > 0:
            key = line[:colon].strip()
            val = _strip_quotes(line[colon + 1:].strip())
            # Skip nested YAML (indented lines, mapping keys)
            if key and not key.startswith("-"):
                fm[key] = val

    return fm


def load_skill_md(skill_dir: Path) -> dict[str, Any] | None:
    """Read SKILL.md frontmatter and return a manifest-like dict."""
    skill_md_path = skill_dir / "SKILL.md"
    if not skill_md_path.is_file():
        return None
    try:
        # Only read first 2KB — frontmatter is always at the top
        with open(skill_md_path, "r", encoding="utf-8") as f:
            header = f.read(2048)
    except OSError as exc:
        logger.warning("skill_md_read_error", path=str(skill_md_path), error=str(exc))
        return None

    fm = _parse_frontmatter(header)

    name = fm.get("name", "")
    description = fm.get("description", "")
    if not name or not description:
        logger.warning("skill_md_missing_fields", path=str(skill_md_path))
        return None

    return {
        "name": name,
        "version": fm.get("version", "1.0.0"),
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
