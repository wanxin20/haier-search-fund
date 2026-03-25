"""Tests for engine/session.py — SessionMapper SQLite CRUD."""

import pytest

from haier_agent.engine.session import SessionMapper


@pytest.fixture
def mapper(tmp_path):
    """Create a SessionMapper with a temporary database."""
    db = str(tmp_path / "test.db")
    return SessionMapper(db)


class TestSessionMapper:
    def test_register_and_get_project_id(self, mapper):
        mapper.register("sess_1", "proj_a")
        assert mapper.get_project_id("sess_1") == "proj_a"

    def test_get_project_id_unknown(self, mapper):
        assert mapper.get_project_id("nonexistent") is None

    def test_register_idempotent(self, mapper):
        mapper.register("sess_1", "proj_a", title="first")
        mapper.register("sess_1", "proj_a", title="second")  # INSERT OR IGNORE
        sessions = mapper.get_project_sessions("proj_a")
        assert len(sessions) == 1

    def test_get_project_sessions(self, mapper):
        mapper.register("sess_1", "proj_a")
        mapper.register("sess_2", "proj_a")
        mapper.register("sess_3", "proj_b")
        sessions_a = mapper.get_project_sessions("proj_a")
        sessions_b = mapper.get_project_sessions("proj_b")
        assert len(sessions_a) == 2
        assert len(sessions_b) == 1

    def test_get_project_sessions_empty(self, mapper):
        assert mapper.get_project_sessions("nonexistent") == []

    def test_delete(self, mapper):
        mapper.register("sess_1", "proj_a")
        assert mapper.delete("sess_1") is True
        assert mapper.get_project_id("sess_1") is None

    def test_delete_nonexistent(self, mapper):
        assert mapper.delete("nonexistent") is False

    def test_session_fields(self, mapper):
        mapper.register("sess_1", "proj_a", title="My Session")
        sessions = mapper.get_project_sessions("proj_a")
        s = sessions[0]
        assert s["sdk_session_id"] == "sess_1"
        assert s["project_id"] == "proj_a"
        assert s["title"] == "My Session"
        assert "created_at" in s
