"""Configuration for external (HTTP) skill endpoints."""
from pathlib import Path
import json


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
                manifests.append(data)
        except (json.JSONDecodeError, KeyError):
            continue
    return manifests
