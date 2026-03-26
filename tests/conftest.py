"""Shared pytest fixtures for API endpoint tests."""

import pytest
from pathlib import Path


@pytest.fixture
def tmp_data_dir(tmp_path):
    """Provide a temporary data directory for tests."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    for sub in ("projects", "uploads", "cache"):
        (data_dir / sub).mkdir()
    return data_dir


@pytest.fixture
def mock_settings(tmp_data_dir, tmp_path):
    """Provide test-safe AppSettings backed by tmp directories."""
    from haier_agent.config import AppSettings

    return AppSettings(
        db_path=str(tmp_path / "test.db"),
        chroma_path=str(tmp_path / "chroma"),
        skills_dir=str(tmp_path / "skills"),
        sdk_cwd=str(tmp_data_dir),
        dev=True,
    )
