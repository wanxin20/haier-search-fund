"""Shared pytest fixtures for API endpoint tests."""

import pytest
from unittest.mock import patch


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


@pytest.fixture
def app_with_settings(mock_settings):
    """Create app with mocked settings for all API modules."""
    from haier_agent.server.app import create_app

    with patch("haier_agent.api.files.get_settings", return_value=mock_settings), \
         patch("haier_agent.api.memory.get_settings", return_value=mock_settings), \
         patch("haier_agent.api.skills.get_settings", return_value=mock_settings), \
         patch("haier_agent.api.sessions.get_settings", return_value=mock_settings), \
         patch("haier_agent.api.parse.get_settings", return_value=mock_settings), \
         patch("haier_agent.server.security.get_settings", return_value=mock_settings):
        yield create_app()
