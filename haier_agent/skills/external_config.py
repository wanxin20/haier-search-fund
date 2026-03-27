"""Configuration for external (HTTP) skill endpoints."""
from pathlib import Path
import json
from typing import Any


_REQUIRED_KEYS = {"name", "type", "url"}


def load_external_manifest(ext_dir: Path, skill_name: str) -> dict[str, Any] | None:
    """Load a single external skill manifest by name.

    Returns the parsed dict (with ``_dir`` injected) or *None*.
    """
    path = ext_dir / f"{skill_name}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if data.get("type") != "external" or not _REQUIRED_KEYS.issubset(data.keys()):
        return None
    data["_dir"] = str(ext_dir)
    return data


def load_external_skills(skills_dir: Path) -> list[dict]:
    """Load external skill manifests from skills_dir/external/*.json"""
    ext_dir = skills_dir / "external"
    if not ext_dir.exists():
        return []
    manifests = []
    for f in sorted(ext_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            if data.get("type") == "external" and data.get("url") and data.get("name"):
                data["_dir"] = str(ext_dir)
                manifests.append(data)
        except (json.JSONDecodeError, KeyError):
            continue
    return manifests
