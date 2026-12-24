"""Single prediction, batch prediction, and prediction history API routes.

Endpoints (TDD Section 11.2):
- POST /predict/single
- POST /predict/batch
- GET  /predictions/history
"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from backend.dependencies import require_any_authenticated_role
from backend.services.prediction_service import (
    BatchStateError,
    PredictionInputError,
    list_prediction_history,
    run_batch_prediction,
    run_single_prediction,
)
from backend.services.upload_service import UploadNotFoundError, UploadValidationError
from database.db_connection import get_db
from database.models import RiskCategory, UserRecord
from ml.predict import ModelLoadError

router = APIRouter(tags=["Predictions"])


class BatchPredictionRequest(BaseModel):
    upload_id: int = Field(..., ge=1)
    include_explanation: bool = Field(default=True)
    top_k: int = Field(default=5, ge=1, le=19)


@router.post("/predict/single", status_code=status.HTTP_200_OK)
def predict_single_route(
    customer_data: dict[str, Any] = Body(...),
    include_explanation: bool = Query(default=True),
    top_k: int = Query(default=5, ge=1, le=19),
    current_user: UserRecord = Depends(require_any_authenticated_role),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Validate and predict churn for one customer, persisting history and SHAP factors."""
    try:
        return run_single_prediction(
            conn,
            user=current_user,
            customer_data=customer_data,
            include_explanation=include_explanation,
            top_k=top_k,
        )
    except PredictionInputError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ModelLoadError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Prediction model is unavailable.",
        ) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save prediction record.",
        ) from exc


@router.post("/predict/batch", status_code=status.HTTP_200_OK)
def predict_batch_route(
    payload: BatchPredictionRequest,
    current_user: UserRecord = Depends(require_any_authenticated_role),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Run partial-safe batch churn predictions for a validated ``upload_id``."""
    try:
        return run_batch_prediction(
            conn,
            user=current_user,
            upload_id=payload.upload_id,
            include_explanation=payload.include_explanation,
            top_k=payload.top_k,
        )
    except UploadNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except (BatchStateError, UploadValidationError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ModelLoadError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Prediction model is unavailable.",
        ) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during batch prediction.",
        ) from exc


@router.get("/predictions/history", status_code=status.HTTP_200_OK)
def get_prediction_history_route(
    customer_reference: str | None = Query(default=None),
    risk_category: RiskCategory | None = Query(default=None),
    batch_id: int | None = Query(default=None, ge=1),
    user_id: int | None = Query(default=None, ge=1, description="Manager-only filter"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: UserRecord = Depends(require_any_authenticated_role),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Return authorized prediction history (Manager: all, Employee: own only)."""
    try:
        return list_prediction_history(
            conn,
            user=current_user,
            customer_reference=customer_reference,
            risk_category=risk_category,
            batch_id=batch_id,
            filter_user_id=user_id,
            limit=limit,
            offset=offset,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve prediction history.",
        ) from exc
