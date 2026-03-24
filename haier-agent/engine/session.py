"""Session management — persists conversations in SQLite."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from ..utils.logger import get_logger

logger = get_logger(__name__)


class SessionManager:
    """Thin wrapper around SQLite for session + message persistence."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_tables()

    # ------------------------------------------------------------------
    # Connection helpers
    # ------------------------------------------------------------------

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _ensure_tables(self) -> None:
        """Idempotently create required tables."""
        ddl = """
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            title TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_project
            ON sessions(project_id);

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            project_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_messages_session_time
            ON messages(session_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_messages_project_time
            ON messages(project_id, created_at DESC);
        """
        with self._conn() as conn:
            conn.executescript(ddl)

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def ensure_session(self, session_id: str, project_id: str) -> None:
        """Create the session row if it does not exist."""
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT id FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if existing is None:
                conn.execute(
                    "INSERT INTO sessions (id, project_id) VALUES (?, ?)",
                    (session_id, project_id),
                )
                logger.info("session_created", session_id=session_id)

    def list_sessions(self, project_id: str) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions WHERE project_id = ? ORDER BY updated_at DESC",
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_session(self, session_id: str) -> bool:
        with self._conn() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    def add_message(
        self,
        session_id: str,
        project_id: str,
        role: str,
        content: str | list[Any],
    ) -> int:
        """Insert a message and return its row id."""
        # content may be a list of content blocks — serialise to JSON
        if isinstance(content, list):
            text = json.dumps(
                [
                    b if isinstance(b, dict) else {"type": "text", "text": str(b)}
                    for b in content
                ],
                ensure_ascii=False,
            )
        else:
            text = content

        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO messages (session_id, project_id, role, content) "
                "VALUES (?, ?, ?, ?)",
                (session_id, project_id, role, text),
            )
            # Touch session updated_at
            conn.execute(
                "UPDATE sessions SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (session_id,),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def get_messages(
        self,
        session_id: str,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Return the most recent *limit* messages for the session, oldest first."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT role, content, created_at FROM messages "
                "WHERE session_id = ? ORDER BY created_at ASC LIMIT ?",
                (session_id, limit),
            ).fetchall()

        result: list[dict[str, Any]] = []
        for r in rows:
            content = r["content"]
            # Try to deserialise content blocks
            try:
                parsed = json.loads(content)
                if isinstance(parsed, list):
                    content = parsed
            except (json.JSONDecodeError, TypeError):
                pass
            result.append({"role": r["role"], "content": content})
        return result

    def count_tokens_estimate(self, session_id: str) -> int:
        """Rough token estimate: 1 token ≈ 4 chars (CJK ≈ 1.5 chars)."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(LENGTH(content)), 0) AS total "
                "FROM messages WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        chars = row["total"] if row else 0
        return int(chars / 2.5)  # conservative estimate for mixed CJK/EN
