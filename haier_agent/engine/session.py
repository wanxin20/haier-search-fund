"""Session mapping — maps SDK session IDs to project IDs."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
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

    def update_title(self, sdk_session_id: str, title: str) -> bool:
        """更新会话标题。返回是否成功更新。"""
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE session_map SET title = ? WHERE sdk_session_id = ?",
                (title, sdk_session_id),
            )
            return cur.rowcount > 0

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
        """Remove a session mapping and clean up SDK storage."""
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM session_map WHERE sdk_session_id = ?",
                (sdk_session_id,),
            )
            deleted = cur.rowcount > 0
        # Best-effort: 清理 SDK 磁盘上的 .jsonl 会话文件
        self._cleanup_sdk_session_file(sdk_session_id)
        return deleted

    def _cleanup_sdk_session_file(self, session_id: str) -> None:
        """尝试删除 SDK 存储的会话文件。

        路径规则: ~/.claude/projects/<sanitize(realpath(cwd))>/<session_id>.jsonl
        内联路径计算，不依赖 SDK 内部 API，升级安全。
        """
        try:
            cwd = self.sdk_cwd
            if not cwd:
                return
            config_dir = os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
            resolved = unicodedata.normalize("NFC", os.path.realpath(cwd))
            sanitized = re.sub(r"[^a-zA-Z0-9]", "-", resolved)
            session_file = Path(config_dir) / "projects" / sanitized / f"{session_id}.jsonl"
            session_file.unlink(missing_ok=True)
            logger.info("sdk_session_file_deleted", path=str(session_file))
        except Exception as exc:
            logger.debug("sdk_session_cleanup_skipped", error=str(exc))

    # ------------------------------------------------------------------
    # SDK session data access (delegates to SDK)
    # ------------------------------------------------------------------

    def get_session_history(self, sdk_session_id: str, limit: int = 100):
        """Retrieve conversation messages from SDK session storage."""
        return sdk_get_session_messages(
            sdk_session_id, directory=self.sdk_cwd, limit=limit
        )
