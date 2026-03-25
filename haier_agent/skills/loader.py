"""Scan a skills directory and parse each skill.json manifest."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..utils.logger import get_logger

logger = get_logger(__name__)

MANIFEST_NAME = "skill.json"


def load_skill_manifest(skill_dir: Path) -> dict[str, Any] | None:
    """Read and validate a single skill manifest.

    Returns the parsed dict or *None* if the manifest is missing / invalid.
    """
    manifest_path = skill_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("skill_manifest_invalid", path=str(manifest_path), error=str(exc))
        return None

    required_keys = {"name", "version", "description", "type"}
    if not required_keys.issubset(data.keys()):
        logger.warning(
            "skill_manifest_missing_keys",
            path=str(manifest_path),
            missing=list(required_keys - data.keys()),
        )
        return None

    # Inject the directory path so downstream code knows where to find assets
    data["_dir"] = str(skill_dir)
    return data


def scan_skills_dir(skills_dir: str) -> list[dict[str, Any]]:
    """Walk *skills_dir* and return manifests for every valid skill found."""
    root = Path(skills_dir)
    if not root.is_dir():
        return []

    manifests: list[dict[str, Any]] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        manifest = load_skill_manifest(child)
        if manifest is not None:
            manifests.append(manifest)
            logger.info("skill_discovered", skill=manifest["name"])
    return manifests
