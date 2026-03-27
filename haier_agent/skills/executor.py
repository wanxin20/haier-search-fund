"""Skill execution dispatcher — routes execution by skill type."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .loader import load_skill_manifest
from .sandbox import run_in_sandbox
from .http_caller import call_external_skill
from ..errors import SkillExecutionError
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SkillExecutor:
    """Dispatches skill execution based on the skill's ``type`` field."""

    def __init__(self, skills_dir: str):
        self.skills_dir = skills_dir

    async def execute(self, skill_name: str, input_data: dict[str, Any]) -> str:
        """Execute a skill and return its text result."""
        # Try standard layout first: skills_dir/{skill_name}/skill.json
        skill_dir = Path(self.skills_dir) / skill_name
        manifest = load_skill_manifest(skill_dir)

        # Fallback: external skills live in skills_dir/external/{skill_name}.json
        if manifest is None:
            ext_path = Path(self.skills_dir) / "external" / f"{skill_name}.json"
            if ext_path.is_file():
                try:
                    import json
                    data = json.loads(ext_path.read_text(encoding="utf-8"))
                    if data.get("type") == "external":
                        data["_dir"] = str(ext_path.parent)
                        manifest = data
                except (json.JSONDecodeError, OSError):
                    pass

        if manifest is None:
            raise SkillExecutionError(skill_name, "技能清单不存在或无效")

        skill_type = manifest.get("type", "internal")

        try:
            if skill_type == "internal":
                return await self._run_internal(manifest, input_data)
            elif skill_type == "external":
                return await self._run_external(manifest, input_data)
            elif skill_type == "builtin":
                return await self._run_builtin(manifest, input_data)
            else:
                raise SkillExecutionError(skill_name, f"未知技能类型: {skill_type}")
        except SkillExecutionError:
            raise
        except Exception as exc:
            logger.error("skill_execution_error", skill=skill_name, error=str(exc))
            raise SkillExecutionError(skill_name, str(exc)) from exc

    async def _run_internal(
        self, manifest: dict[str, Any], input_data: dict[str, Any]
    ) -> str:
        """Run an internal (subprocess-sandboxed) skill."""
        skill_dir = Path(manifest["_dir"])
        entry = manifest.get("entry", "main.py")
        timeout = manifest.get("timeout", 30)

        result = await run_in_sandbox(
            script_path=str(skill_dir / entry),
            input_data=input_data,
            timeout=timeout,
            cwd=str(skill_dir),
        )
        return result

    async def _run_external(
        self, manifest: dict[str, Any], input_data: dict[str, Any]
    ) -> str:
        """Call an external HTTP-based skill."""
        url = manifest.get("url", "")
        if not url:
            raise SkillExecutionError(manifest["name"], "外部技能缺少 url 配置")
        return await call_external_skill(url, input_data, timeout=manifest.get("timeout", 15))

    async def _run_builtin(
        self, manifest: dict[str, Any], input_data: dict[str, Any]
    ) -> str:
        """Builtin skills are resolved via engine tools — should not reach here normally."""
        raise SkillExecutionError(
            manifest["name"], "内置技能应由 engine/tools.py 直接处理"
        )
