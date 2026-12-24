"""User administration audit logging service.

Aligned with FRD V1.2 (FR-014, Section 10.4) and TDD V1.4 (Table 6, Sections 7.5, 13.5).
Never persists passwords, password hashes, JWTs, or other authentication secrets.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from database.db_connection import utc_now_iso
from database.models import AuditAction, UserAuditLogRecord

FORBIDDEN_AUDIT_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "plain_password",
        "new_password",
        "old_password",
        "current_password",
        "token",
        "access_token",
        "refresh_token",
        "jwt",
        "secret",
        "jwt_secret_key",
        "authorization",
        "jti",
        "token_id",
    }
)


def _assert_no_sensitive_keys(obj: Any) -> None:
    """Recursively ensure audit details never include authentication secrets."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key).strip().lower() in FORBIDDEN_AUDIT_KEYS:
                raise ValueError(f"Sensitive field {key!r} is forbidden in audit logs.")
            _assert_no_sensitive_keys(value)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _assert_no_sensitive_keys(item)


def record_audit_log(
    conn: sqlite3.Connection,
    *,
    actor_user_id: int,
    target_user_id: int,
    action: AuditAction,
    details: dict[str, Any],
    action_timestamp: str | None = None,
) -> UserAuditLogRecord:
    """Insert a non-sensitive user administration audit record.

    This helper intentionally does **not** start its own transaction so that
    calling services can commit the user-management mutation and its audit
    record atomically in a single database transaction.
    """
    if not isinstance(details, dict):
        raise ValueError("Audit log details must be a dictionary.")
    _assert_no_sensitive_keys(details)

    timestamp = utc_now_iso() if action_timestamp is None else action_timestamp
    serialized_details = json.dumps(details, sort_keys=True)

    cursor = conn.execute(
        """
        INSERT INTO user_audit_logs (
            actor_user_id, target_user_id, action, details, action_timestamp
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (actor_user_id, target_user_id, action.value, serialized_details, timestamp),
    )
    audit_id = int(cursor.lastrowid)
    return UserAuditLogRecord(
        audit_id=audit_id,
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        action=action,
        details=serialized_details,
        action_timestamp=timestamp,
    )


def _build_audit_filters(
    *,
    actor_user_id: int | None,
    target_user_id: int | None,
    action: AuditAction | None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if actor_user_id is not None:
        clauses.append("a.actor_user_id = ?")
        params.append(actor_user_id)
    if target_user_id is not None:
        clauses.append("a.target_user_id = ?")
        params.append(target_user_id)
    if action is not None:
        clauses.append("a.action = ?")
        params.append(action.value)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def count_audit_logs(
    conn: sqlite3.Connection,
    *,
    actor_user_id: int | None = None,
    target_user_id: int | None = None,
    action: AuditAction | None = None,
) -> int:
    """Count matching user administration audit records."""
    where_sql, params = _build_audit_filters(
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        action=action,
    )
    row = conn.execute(
        f"SELECT COUNT(*) AS cnt FROM user_audit_logs a {where_sql}",
        params,
    ).fetchone()
    return int(row["cnt"])


def list_audit_logs(
    conn: sqlite3.Connection,
    *,
    actor_user_id: int | None = None,
    target_user_id: int | None = None,
    action: AuditAction | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Retrieve non-sensitive user administration audit records newest first."""
    where_sql, params = _build_audit_filters(
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        action=action,
    )
    query_params = [*params, limit, offset]
    rows = conn.execute(
        f"""
        SELECT
            a.audit_id,
            a.actor_user_id,
            actor.full_name AS actor_full_name,
            actor.email AS actor_email,
            a.target_user_id,
            target.full_name AS target_full_name,
            target.email AS target_email,
            a.action,
            a.details,
            a.action_timestamp
        FROM user_audit_logs a
        JOIN users actor ON actor.user_id = a.actor_user_id
        JOIN users target ON target.user_id = a.target_user_id
        {where_sql}
        ORDER BY a.action_timestamp DESC, a.audit_id DESC
        LIMIT ? OFFSET ?
        """,
        query_params,
    ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        raw_details = row["details"]
        try:
            parsed_details: Any = json.loads(raw_details)
        except (TypeError, ValueError):
            parsed_details = raw_details

        results.append(
            {
                "audit_id": int(row["audit_id"]),
                "actor_user_id": int(row["actor_user_id"]),
                "actor_full_name": str(row["actor_full_name"]),
                "actor_email": str(row["actor_email"]),
                "target_user_id": int(row["target_user_id"]),
                "target_full_name": str(row["target_full_name"]),
                "target_email": str(row["target_email"]),
                "action": str(row["action"]),
                "details": parsed_details,
                "action_timestamp": str(row["action_timestamp"]),
            }
        )
    return results
