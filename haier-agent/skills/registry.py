"""Runtime skill registry — scans, loads, and converts skills to function_tool defs."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from .loader import scan_skills_dir
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SkillRegistry:
    """Manages the set of installed skills available to the agent."""

    def __init__(self, skills_dir: str):
        self.skills_dir = skills_dir
        self._skills: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Scanning
    # ------------------------------------------------------------------

    def scan(self) -> None:
        """Re-scan the skills directory and rebuild the internal registry."""
        self._skills.clear()
        for manifest in scan_skills_dir(self.skills_dir):
            name = manifest["name"]
            self._skills[name] = manifest

    def all(self) -> list[dict[str, Any]]:
        """Return all loaded skill manifests."""
        return list(self._skills.values())

    def get(self, name: str) -> dict[str, Any] | None:
        return self._skills.get(name)

    # ------------------------------------------------------------------
    # Tool conversion
    # ------------------------------------------------------------------

    def _load_as_tool(self, manifest: dict[str, Any]) -> dict[str, Any]:
        """Convert a skill manifest into an Anthropic tool definition."""
        input_schema = manifest.get("input_schema", {
            "type": "object",
            "properties": {},
        })
        return {
            "name": manifest["name"],
            "description": manifest.get("description", ""),
            "input_schema": input_schema,
        }

    def as_tools(self) -> list[dict[str, Any]]:
        """Return Anthropic-compatible tool definitions for all enabled skills."""
        tools: list[dict[str, Any]] = []
        for manifest in self._skills.values():
            if manifest.get("enabled", True):
                tools.append(self._load_as_tool(manifest))
        return tools

    # ------------------------------------------------------------------
    # Install / Uninstall
    # ------------------------------------------------------------------

    def install(self, source: str, name: str | None = None) -> str:
        """Install a skill from a local directory path.

        Copies the source directory into the skills_dir.
        Returns the skill name.
        """
        src = Path(source)
        if not src.is_dir():
            raise FileNotFoundError(f"技能源目录不存在: {source}")

        manifest_path = src / "skill.json"
        if not manifest_path.is_file():
            raise ValueError(f"技能目录缺少 skill.json: {source}")

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        skill_name = name or manifest.get("name", src.name)

        dest = Path(self.skills_dir) / skill_name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(str(src), str(dest))

        # Reload
        self.scan()
        logger.info("skill_installed", name=skill_name)
        return skill_name

    def uninstall(self, name: str) -> bool:
        """Remove a skill by name. Returns True if removed."""
        dest = Path(self.skills_dir) / name
        if not dest.exists():
            return False
        shutil.rmtree(dest)
        self._skills.pop(name, None)
        logger.info("skill_uninstalled", name=name)
        return True
