"""Manager-only Model Metrics API route (GET /model/metrics)."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from backend.dependencies import require_manager
from backend.services.prediction_service import get_model_metrics
from database.db_connection import get_db
from database.models import UserRecord

router = APIRouter(prefix="/model", tags=["Model Performance"])


@router.get("/metrics", status_code=status.HTTP_200_OK)
def model_metrics_route(
    current_manager: UserRecord = Depends(require_manager),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Return saved offline model comparison metrics from SQLite (no retraining)."""
    _ = current_manager
    try:
        return get_model_metrics(conn)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve model metrics.",
        ) from exc
