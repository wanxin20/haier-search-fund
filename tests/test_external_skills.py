import json
import pytest
from pathlib import Path
from haier_agent.skills.external_config import load_external_skills


def test_loads_external_skill(tmp_path):
    ext_dir = tmp_path / "external"
    ext_dir.mkdir()
    manifest = {
        "name": "test_api_skill",
        "version": "1.0.0",
        "type": "external",
        "description": "Test HTTP skill",
        "url": "https://example.com/api/skill",
        "input_schema": {"type": "object"},
    }
    (ext_dir / "test.json").write_text(json.dumps(manifest))
    skills = load_external_skills(tmp_path)
    assert len(skills) == 1
    assert skills[0]["name"] == "test_api_skill"


def test_ignores_non_external(tmp_path):
    ext_dir = tmp_path / "external"
    ext_dir.mkdir()
    manifest = {"name": "internal_skill", "type": "internal", "version": "1.0.0"}
    (ext_dir / "test.json").write_text(json.dumps(manifest))
    skills = load_external_skills(tmp_path)
    assert len(skills) == 0


def test_ignores_missing_url(tmp_path):
    ext_dir = tmp_path / "external"
    ext_dir.mkdir()
    manifest = {"name": "no_url", "type": "external", "version": "1.0.0"}
    (ext_dir / "test.json").write_text(json.dumps(manifest))
    skills = load_external_skills(tmp_path)
    assert len(skills) == 0


def test_empty_dir(tmp_path):
    skills = load_external_skills(tmp_path)
    assert skills == []


def test_handles_invalid_json(tmp_path):
    ext_dir = tmp_path / "external"
    ext_dir.mkdir()
    (ext_dir / "bad.json").write_text("not json")
    skills = load_external_skills(tmp_path)
    assert skills == []
