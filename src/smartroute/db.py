"""SQLite engine helpers matching Phase 2 schema-on-write conventions."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
MIGRATIONS_DIR = PACKAGE_ROOT / "migrations"
DEFAULT_DB_PATH = Path(os.environ.get("DATABASE_PATH", "data/smartroute.db"))


def connect(
    db_path: str | Path | None = None,
    *,
    check_same_thread: bool = True,
) -> sqlite3.Connection:
    path = Path(db_path or DEFAULT_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate(conn: sqlite3.Connection) -> None:
    """Apply ordered SQL migrations once each. Safe to re-run."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "id TEXT PRIMARY KEY NOT NULL, "
        "applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    for sql_file in sorted(MIGRATIONS_DIR.glob("*.sql")):
        migration_id = sql_file.name
        already = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE id = ?",
            (migration_id,),
        ).fetchone()
        if already:
            continue
        script = sql_file.read_text(encoding="utf-8")
        conn.executescript(script)
        conn.execute(
            "INSERT INTO schema_migrations(id) VALUES (?)",
            (migration_id,),
        )
    conn.commit()


def reset_database(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Drop and recreate the isolated demo/test database."""
    path = Path(db_path or DEFAULT_DB_PATH)
    if path.exists():
        path.unlink()
    conn = connect(path)
    migrate(conn)
    return conn
