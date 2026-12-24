"""Manager-only User Administration Audit Logs API route.

Endpoint (TDD Section 11.2):
- GET /users/audit-logs
"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.dependencies import require_manager
from backend.services.audit_service import count_audit_logs, list_audit_logs
from database.db_connection import get_db
from database.models import AuditAction, UserRecord

router = APIRouter(prefix="/users", tags=["User Administration Audit Logs"])


@router.get("/audit-logs", status_code=status.HTTP_200_OK)
def get_audit_logs_route(
    actor_user_id: int | None = Query(default=None, ge=1),
    target_user_id: int | None = Query(default=None, ge=1),
    action: AuditAction | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_manager: UserRecord = Depends(require_manager),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve user administration audit records (Manager only)."""
    _ = current_manager
    try:
        logs = list_audit_logs(
            conn,
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            action=action,
            limit=limit,
            offset=offset,
        )
        total = count_audit_logs(
            conn,
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            action=action,
        )
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve audit records.",
        ) from exc

    return {
        "audit_logs": logs,
        "total": total,
        "limit": limit,
        "offset": offset,
    }
