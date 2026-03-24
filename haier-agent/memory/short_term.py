"""Short-term memory: SQLite-backed conversation buffer with token budget window."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from ..utils.logger import get_logger

logger = get_logger(__name__)


class ShortTermMemory:
    """Maintains a sliding window of recent messages within a token budget."""

    def __init__(self, db_path: str, token_budget: int = 120_000):
        self.db_path = db_path
        self.token_budget = token_budget
        self._ensure_table()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_table(self) -> None:
        ddl = """
        CREATE TABLE IF NOT EXISTS short_term_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            token_estimate INT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_stm_session
            ON short_term_memory(session_id, created_at ASC);
        """
        with self._conn() as conn:
            conn.executescript(ddl)

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """Rough token count: ~2.5 chars per token for mixed CJK/EN."""
        return max(1, int(len(text) / 2.5))

    def append(self, session_id: str, role: str, content: str) -> None:
        tokens = self._estimate_tokens(content)
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO short_term_memory (session_id, role, content, token_estimate) "
                "VALUES (?, ?, ?, ?)",
                (session_id, role, content, tokens),
            )

    def get_window(self, session_id: str) -> list[dict[str, Any]]:
        """Return messages within the token budget, newest first then reversed."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT role, content, token_estimate FROM short_term_memory "
                "WHERE session_id = ? ORDER BY created_at DESC",
                (session_id,),
            ).fetchall()

        # Walk backwards (newest first), accumulating until budget exhausted
        selected: list[dict[str, Any]] = []
        remaining = self.token_budget
        for row in rows:
            if row["token_estimate"] > remaining:
                break
            remaining -= row["token_estimate"]
            selected.append({"role": row["role"], "content": row["content"]})

        selected.reverse()  # chronological order
        return selected

    def clear(self, session_id: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "DELETE FROM short_term_memory WHERE session_id = ?",
                (session_id,),
            )
