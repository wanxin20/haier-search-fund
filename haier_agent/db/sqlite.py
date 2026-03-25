"""SQLite connection management and migration runner."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ..utils.logger import get_logger

logger = get_logger(__name__)


def get_connection(db_path: str) -> sqlite3.Connection:
    """Open (or create) the SQLite database and return a connection.

    Enables WAL mode for better concurrent read performance.
    """
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def run_migrations(db_path: str) -> None:
    """Execute all SQL migration files in order."""
    migrations_dir = Path(__file__).parent / "migrations"
    if not migrations_dir.is_dir():
        return

    conn = get_connection(db_path)

    # Create a migrations tracking table
    conn.execute(
        "CREATE TABLE IF NOT EXISTS _migrations ("
        "  name TEXT PRIMARY KEY,"
        "  applied_at TEXT DEFAULT (datetime('now'))"
        ")"
    )

    applied = {
        row["name"]
        for row in conn.execute("SELECT name FROM _migrations").fetchall()
    }

    for sql_file in sorted(migrations_dir.glob("*.sql")):
        if sql_file.name in applied:
            continue
        logger.info("applying_migration", migration=sql_file.name)
        sql = sql_file.read_text(encoding="utf-8")
        conn.executescript(sql)
        conn.execute("INSERT INTO _migrations (name) VALUES (?)", (sql_file.name,))
        conn.commit()

    conn.close()
    logger.info("migrations_complete")
