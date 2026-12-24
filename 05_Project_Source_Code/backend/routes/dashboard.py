"""Manager-only Dashboard Summary API route (GET /dashboard/summary)."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from backend.dependencies import require_manager
from backend.services.prediction_service import get_dashboard_summary
from database.db_connection import get_db
from database.models import UserRecord

router = APIRouter(prefix="/dashboard", tags=["Management Dashboard"])


@router.get("/summary", status_code=status.HTTP_200_OK)
def dashboard_summary_route(
    current_manager: UserRecord = Depends(require_manager),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Return KPIs, risk distribution, embedded FR-010 analytics, and history summaries."""
    _ = current_manager
    try:
        return get_dashboard_summary(conn)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve dashboard summary.",
        ) from exc
