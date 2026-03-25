"""Session mapping — maps SDK session IDs to project IDs."""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import (
    list_sessions as sdk_list_sessions,
    get_session_messages as sdk_get_session_messages,
)

from ..db.sqlite import get_connection
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SessionMapper:
    """Thin SQLite layer mapping sdk_session_id ↔ project_id."""

    def __init__(self, db_path: str, sdk_cwd: str = ""):
        self.db_path = db_path
        self.sdk_cwd = sdk_cwd or None  # None lets SDK search all dirs
        self._ensure_table()

    def _conn(self):
        return get_connection(self.db_path)

    def _ensure_table(self) -> None:
        ddl = """
        CREATE TABLE IF NOT EXISTS session_map (
            sdk_session_id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            title TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_session_map_project
            ON session_map(project_id);
        """
        with self._conn() as conn:
            conn.executescript(ddl)

    def register(self, sdk_session_id: str, project_id: str, title: str = "") -> None:
        """Register a new SDK session under a project."""
        with self._conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO session_map (sdk_session_id, project_id, title) "
                "VALUES (?, ?, ?)",
                (sdk_session_id, project_id, title),
            )

    def get_project_sessions(self, project_id: str) -> list[dict[str, Any]]:
        """List all sessions for a project, enriched with SDK session info."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT sdk_session_id, project_id, title, created_at "
                "FROM session_map WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_project_id(self, sdk_session_id: str) -> str | None:
        """Look up which project a session belongs to."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT project_id FROM session_map WHERE sdk_session_id = ?",
                (sdk_session_id,),
            ).fetchone()
        return row["project_id"] if row else None

    def delete(self, sdk_session_id: str) -> bool:
        """Remove a session mapping."""
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM session_map WHERE sdk_session_id = ?",
                (sdk_session_id,),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # SDK session data access (delegates to SDK)
    # ------------------------------------------------------------------

    def get_session_history(self, sdk_session_id: str, limit: int = 100):
        """Retrieve conversation messages from SDK session storage."""
        return sdk_get_session_messages(
            sdk_session_id, directory=self.sdk_cwd, limit=limit
        )

    def list_all_sdk_sessions(self, limit: int = 50):
        """List SDK sessions (for admin/debug purposes)."""
        return sdk_list_sessions(directory=self.sdk_cwd, limit=limit)
