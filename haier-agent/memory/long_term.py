"""Long-term memory: entity-fact pairs stored in SQLite."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..utils.logger import get_logger

logger = get_logger(__name__)


class LongTermMemory:
    """Persistent key-value store for entity-fact pairs."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_table()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_table(self) -> None:
        ddl = """
        CREATE TABLE IF NOT EXISTS long_term_memory (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'general',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_ltm_category
            ON long_term_memory(category);
        """
        with self._conn() as conn:
            conn.executescript(ddl)

    def upsert(self, key: str, value: str, category: str = "general") -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO long_term_memory (key, value, category, updated_at) "
                "VALUES (?, ?, ?, CURRENT_TIMESTAMP) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, "
                "category=excluded.category, updated_at=CURRENT_TIMESTAMP",
                (key, value, category),
            )
        logger.debug("ltm_upsert", key=key)

    def get(self, key: str) -> str | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT value FROM long_term_memory WHERE key = ?", (key,)
            ).fetchone()
        return row["value"] if row else None

    def delete(self, key: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM long_term_memory WHERE key = ?", (key,)
            )
            return cur.rowcount > 0

    def list_all(
        self, category: str | None = None
    ) -> list[tuple[str, str, str]]:
        """Return (key, value, category) tuples, optionally filtered."""
        with self._conn() as conn:
            if category:
                rows = conn.execute(
                    "SELECT key, value, category FROM long_term_memory "
                    "WHERE category = ? ORDER BY updated_at DESC",
                    (category,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT key, value, category FROM long_term_memory "
                    "ORDER BY updated_at DESC"
                ).fetchall()
        return [(r["key"], r["value"], r["category"]) for r in rows]
