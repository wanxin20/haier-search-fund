"""Offline sync queue with idempotency keys and jitter back-off."""

from __future__ import annotations

import json
import random
import sqlite3
import uuid
from typing import Any

from ..utils.logger import get_logger

logger = get_logger(__name__)


class SyncQueue:
    """SQLite-backed queue for actions that failed to sync and should be retried."""

    MAX_RETRIES = 5

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_table()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_table(self) -> None:
        ddl = """
        CREATE TABLE IF NOT EXISTS sync_queue (
            id TEXT PRIMARY KEY,
            idempotency_key TEXT UNIQUE NOT NULL,
            action TEXT NOT NULL,
            payload TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            retry_count INT DEFAULT 0,
            next_retry_at TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_sq_status
            ON sync_queue(status, next_retry_at);
        """
        with self._conn() as conn:
            conn.executescript(ddl)

    def enqueue(
        self,
        action: str,
        payload: dict[str, Any],
        idempotency_key: str | None = None,
    ) -> str:
        """Add an item to the queue. Returns the item ID.

        If an item with the same idempotency_key already exists and is
        still pending, the existing one is kept (idempotent).
        """
        item_id = str(uuid.uuid4())
        idem_key = idempotency_key or item_id
        payload_json = json.dumps(payload, ensure_ascii=False)

        with self._conn() as conn:
            try:
                conn.execute(
                    "INSERT INTO sync_queue (id, idempotency_key, action, payload) "
                    "VALUES (?, ?, ?, ?)",
                    (item_id, idem_key, action, payload_json),
                )
            except sqlite3.IntegrityError:
                # Idempotency key clash — item already queued
                row = conn.execute(
                    "SELECT id FROM sync_queue WHERE idempotency_key = ?",
                    (idem_key,),
                ).fetchone()
                if row:
                    return row["id"]
        return item_id

    def get_pending(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return up to *limit* pending items ready for retry."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM sync_queue "
                "WHERE status = 'pending' "
                "AND (next_retry_at IS NULL OR next_retry_at <= datetime('now')) "
                "ORDER BY created_at ASC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_done(self, item_id: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE sync_queue SET status = 'done' WHERE id = ?",
                (item_id,),
            )

    def mark_retry(self, item_id: str) -> None:
        """Increment retry count with exponential back-off + jitter."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT retry_count FROM sync_queue WHERE id = ?", (item_id,)
            ).fetchone()
            if not row:
                return
            count = row["retry_count"] + 1
            if count >= self.MAX_RETRIES:
                conn.execute(
                    "UPDATE sync_queue SET status = 'failed', retry_count = ? WHERE id = ?",
                    (count, item_id),
                )
                logger.warning("sync_queue_item_failed", id=item_id, retries=count)
                return

            # Exponential back-off with jitter: 2^count * (0.5..1.5) seconds
            delay_seconds = (2 ** count) * (0.5 + random.random())
            conn.execute(
                "UPDATE sync_queue SET retry_count = ?, "
                "next_retry_at = datetime('now', '+' || ? || ' seconds') "
                "WHERE id = ?",
                (count, int(delay_seconds), item_id),
            )

    def purge_done(self) -> int:
        """Remove completed items. Returns count removed."""
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM sync_queue WHERE status = 'done'")
            return cur.rowcount
