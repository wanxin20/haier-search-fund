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

from ..config import get_engine_dir
from ..db.sqlite import get_connection
from ..utils.logger import get_logger

logger = get_logger(__name__)

# 每个 db_path 只需执行一次 schema 迁移
_schema_ensured: set[str] = set()


def sdk_session_file_path(session_id: str, cwd: str) -> Path:
    """返回 SDK 存储该 session 的 jsonl 文件预期路径。

    路径规则: <CLAUDE_CONFIG_DIR>/projects/<sanitize(realpath(cwd))>/<session_id>.jsonl
    与 SessionMapper._cleanup_sdk_session_file 使用同一 sanitize 算法，
    供 AgentEngine.run() 在 resume 前预检查文件是否存在、做降级决策。
    """
    resolved = unicodedata.normalize("NFC", os.path.realpath(cwd))
    sanitized = re.sub(r"[^a-zA-Z0-9]", "-", resolved)
    return get_engine_dir() / "projects" / sanitized / f"{session_id}.jsonl"


class SessionMapper:
    """Thin SQLite layer mapping sdk_session_id ↔ (project_id, user_id)."""

    def __init__(self, db_path: str, sdk_cwd: str = ""):
        self.db_path = db_path
        self.sdk_cwd = sdk_cwd or None  # None lets SDK search all dirs
        if db_path not in _schema_ensured:
            self._ensure_table()
            _schema_ensured.add(db_path)

    def _conn(self):
        return get_connection(self.db_path)

    def _ensure_table(self) -> None:
        # 基础 DDL — 只包含原始表结构，不引用迁移新增列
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
            # schema 升级：逐列检测并添加缺失列
            cols = {r[1] for r in conn.execute("PRAGMA table_info(session_map)")}
            if "user_id" not in cols:
                conn.execute(
                    "ALTER TABLE session_map ADD COLUMN user_id TEXT NOT NULL DEFAULT ''"
                )
            # user_id 索引（放在 ALTER 之后，确保列已存在）
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_session_map_project_user "
                "ON session_map(project_id, user_id)"
            )
            # usage 持久化列
            for col, typedef in [
                ("last_input_tokens", "INTEGER NOT NULL DEFAULT 0"),
                ("total_output_tokens", "INTEGER NOT NULL DEFAULT 0"),
                ("total_cost_usd", "REAL NOT NULL DEFAULT 0"),
                ("last_model", "TEXT NOT NULL DEFAULT ''"),
                ("updated_at", "TIMESTAMP DEFAULT ''"),
            ]:
                if col not in cols:
                    conn.execute(
                        f"ALTER TABLE session_map ADD COLUMN {col} {typedef}"
                    )

    def register(
        self, sdk_session_id: str, project_id: str, title: str = "", user_id: str = "",
    ) -> None:
        """Register a new SDK session under a project for a specific user."""
        with self._conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO session_map "
                "(sdk_session_id, project_id, user_id, title, updated_at) "
                "VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
                (sdk_session_id, project_id, user_id, title),
            )

    def update_title(self, sdk_session_id: str, title: str) -> bool:
        """更新会话标题。返回是否成功更新。"""
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE session_map SET title = ? WHERE sdk_session_id = ?",
                (title, sdk_session_id),
            )
            return cur.rowcount > 0

    def get_project_sessions(
        self, project_id: str, user_id: str = "",
    ) -> list[dict[str, Any]]:
        """List sessions for a project filtered by user.

        当 user_id 非空时，返回该用户的会话 + 无归属的历史会话（user_id=''）。
        当 user_id 为空时，返回所有会话（向下兼容）。
        """
        _cols = (
            "sdk_session_id, project_id, user_id, title, created_at, updated_at, "
            "last_input_tokens, total_output_tokens, total_cost_usd, last_model"
        )
        with self._conn() as conn:
            if user_id:
                rows = conn.execute(
                    f"SELECT {_cols} FROM session_map "
                    "WHERE project_id = ? AND user_id IN (?, '') "
                    "ORDER BY COALESCE(updated_at, created_at) DESC",
                    (project_id, user_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT {_cols} FROM session_map "
                    "WHERE project_id = ? ORDER BY COALESCE(updated_at, created_at) DESC",
                    (project_id,),
                ).fetchall()
        return [dict(r) for r in rows]

    def update_usage(
        self,
        sdk_session_id: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float = 0,
        model: str = "",
    ) -> None:
        """每轮结束后更新 usage 数据。

        input_tokens 替换（反映当前上下文窗口大小），
        output_tokens 和 cost_usd 累加。
        """
        with self._conn() as conn:
            conn.execute(
                "UPDATE session_map SET "
                "last_input_tokens = ?, "
                "total_output_tokens = total_output_tokens + ?, "
                "total_cost_usd = total_cost_usd + ?, "
                "last_model = CASE WHEN ? != '' THEN ? ELSE last_model END, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE sdk_session_id = ?",
                (input_tokens, output_tokens, cost_usd, model, model, sdk_session_id),
            )

    def get_session_owner(self, sdk_session_id: str) -> str | None:
        """获取会话的归属用户。返回 user_id，会话不存在返回 None。"""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT user_id FROM session_map WHERE sdk_session_id = ?",
                (sdk_session_id,),
            ).fetchone()
        return row["user_id"] if row else None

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
        # 先查 project_id，用于推算 cwd 以清理 .jsonl 文件
        project_id = self.get_project_id(sdk_session_id)
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM session_map WHERE sdk_session_id = ?",
                (sdk_session_id,),
            )
            deleted = cur.rowcount > 0
        # Best-effort: 清理 SDK 磁盘上的 .jsonl 会话文件
        cwd = self.sdk_cwd
        if not cwd and project_id:
            from ..config import get_project_data_dir
            cwd = str(get_project_data_dir(project_id))
        self._cleanup_sdk_session_file(sdk_session_id, cwd_override=cwd)
        return deleted

    def _cleanup_sdk_session_file(
        self, session_id: str, *, cwd_override: str | None = None,
    ) -> None:
        """尝试删除 SDK 存储的会话文件。路径计算复用 sdk_session_file_path。"""
        try:
            cwd = cwd_override or self.sdk_cwd
            if not cwd:
                return
            session_file = sdk_session_file_path(session_id, cwd)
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
