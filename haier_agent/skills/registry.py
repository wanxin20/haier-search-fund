"""Skill registry — scans SKILL.md skills from ~/.haier-agent/engine/skills/."""

from __future__ import annotations

from typing import Any

from .loader import scan_claude_skills_dir
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SkillRegistry:
    """Manages the set of discovered SKILL.md skills for API listing."""

    def __init__(self):
        self._skills: dict[str, dict[str, Any]] = {}

    def scan(self) -> None:
        """Scan engine/skills/ for user-level SKILL.md instruction skills."""
        self._skills.clear()
        for manifest in scan_claude_skills_dir():
            self._skills[manifest["name"]] = manifest

    def all(self) -> list[dict[str, Any]]:
        return list(self._skills.values())

    def get(self, name: str) -> dict[str, Any] | None:
        return self._skills.get(name)
