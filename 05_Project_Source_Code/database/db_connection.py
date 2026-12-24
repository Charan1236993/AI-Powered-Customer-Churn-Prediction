"""SQLite database connection, initialization, and transaction management."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "churn_prediction.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


def get_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve the SQLite database file path from argument or environment."""
    if db_path is not None:
        return Path(db_path)
    env_path = os.getenv("CHURN_DB_PATH")
    if env_path and env_path.strip():
        return Path(env_path.strip())
    return DEFAULT_DB_PATH


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open a configured SQLite connection with foreign-key enforcement.

    Uses ``isolation_level=None`` so transactions are controlled explicitly
    via :func:`transaction` (including ``BEGIN IMMEDIATE`` for concurrent writes).
    """
    resolved_path = get_db_path(db_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(
        str(resolved_path),
        timeout=30.0,
        isolation_level=None,
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def transaction(
    conn: sqlite3.Connection,
    *,
    immediate: bool = False,
) -> Generator[sqlite3.Connection, None, None]:
    """Execute a block inside an explicit SQLite transaction.

    Commits on normal exit and rolls back if any exception is raised.
    Set ``immediate=True`` to acquire a RESERVED write lock at transaction start
    (used for concurrency-safe operations such as initial Manager provisioning).
    """
    begin_stmt = "BEGIN IMMEDIATE" if immediate else "BEGIN"
    conn.execute(begin_stmt)
    try:
        yield conn
        conn.execute("COMMIT")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def init_db(db_path: Path | str | None = None) -> Path:
    """Create all database tables and indexes defined in ``schema.sql``."""
    resolved_path = get_db_path(db_path)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    conn = get_connection(resolved_path)
    try:
        conn.executescript(schema_sql)
        # Ensure foreign keys stay enabled on this connection after executescript.
        conn.execute("PRAGMA foreign_keys = ON;")
    finally:
        conn.close()
    return resolved_path


def get_db() -> Generator[sqlite3.Connection, None, None]:
    """FastAPI dependency yielding a per-request SQLite connection."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()
