"""Isolated local Ollama AI assistant routes (/ai/*).

Endpoints:
- GET  /ai/status          (Manager or Retention Employee)
- POST /ai/explain         (Manager or Retention Employee)
- POST /ai/batch-summary   (Manager or Retention Employee)
- POST /ai/manager-summary (Manager only)

AI outputs are strictly informational and never modify ML predictions,
probabilities, risk tiers, thresholds, or database records.
"""

from __future__ import annotations

import sqlite3
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.dependencies import require_any_authenticated_role, require_manager
from backend.services.ollama_service import (
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
    build_batch_summary_prompt,
    build_manager_summary_prompt,
    build_prediction_explanation_prompt,
    check_ollama_status,
    generate_text,
)
from backend.services.prediction_service import get_dashboard_summary
from database.db_connection import get_db
from database.models import UserRecord

router = APIRouter(prefix="/ai", tags=["Local AI Assistant (Ollama)"])


class ExplanationFactorInput(BaseModel):
    feature: str = Field(..., min_length=1, max_length=120)
    value: str | int | float | None = Field(default=None)
    shap_value: float
    direction: Literal["increases_churn_risk", "decreases_churn_risk", "neutral"]


class ExplainPredictionRequest(BaseModel):
    predicted_label: Literal["Churn", "No Churn"]
    churn_probability: float = Field(..., ge=0.0, le=1.0)
    risk_category: Literal["Low", "Medium", "High"]
    factors: list[ExplanationFactorInput] = Field(default_factory=list, max_length=19)


class BatchSummaryRequest(BaseModel):
    upload_status: Literal["COMPLETED", "PARTIAL_SUCCESS", "FAILED"]
    total_records: int = Field(..., ge=0)
    valid_records: int = Field(..., ge=0)
    invalid_records: int = Field(..., ge=0)
    duplicate_count: int = Field(..., ge=0)
    successful_records: int = Field(..., ge=0)
    failed_records: int = Field(..., ge=0)
    predicted_churn_count: int = Field(..., ge=0)
    predicted_no_churn_count: int = Field(..., ge=0)
    low_risk_count: int = Field(..., ge=0)
    medium_risk_count: int = Field(..., ge=0)
    high_risk_count: int = Field(..., ge=0)


def _handle_ollama_error(exc: Exception) -> HTTPException:
    if isinstance(exc, OllamaTimeoutError):
        return HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        )
    if isinstance(exc, OllamaUnavailableError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, OllamaResponseError):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Local AI assistant encountered an error.",
    )


@router.get("/status", status_code=status.HTTP_200_OK)
def ai_status_route(
    current_user: UserRecord = Depends(require_any_authenticated_role),
) -> dict[str, Any]:
    _ = current_user
    try:
        return check_ollama_status()
    except (OllamaUnavailableError, OllamaResponseError) as exc:
        raise _handle_ollama_error(exc) from exc


@router.post("/explain", status_code=status.HTTP_200_OK)
def ai_explain_route(
    payload: ExplainPredictionRequest,
    current_user: UserRecord = Depends(require_any_authenticated_role),
) -> dict[str, Any]:
    _ = current_user
    prompt = build_prediction_explanation_prompt(
        predicted_label=payload.predicted_label,
        churn_probability=payload.churn_probability,
        risk_category=payload.risk_category,
        factors=[item.model_dump() for item in payload.factors],
    )
    try:
        return generate_text(prompt)
    except (OllamaTimeoutError, OllamaUnavailableError, OllamaResponseError) as exc:
        raise _handle_ollama_error(exc) from exc


@router.post("/batch-summary", status_code=status.HTTP_200_OK)
def ai_batch_summary_route(
    payload: BatchSummaryRequest,
    current_user: UserRecord = Depends(require_any_authenticated_role),
) -> dict[str, Any]:
    _ = current_user
    prompt = build_batch_summary_prompt(payload.model_dump())
    try:
        return generate_text(prompt)
    except (OllamaTimeoutError, OllamaUnavailableError, OllamaResponseError) as exc:
        raise _handle_ollama_error(exc) from exc


@router.post("/manager-summary", status_code=status.HTTP_200_OK)
def ai_manager_summary_route(
    current_manager: UserRecord = Depends(require_manager),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    _ = current_manager
    try:
        dashboard = get_dashboard_summary(conn)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve authorized dashboard metrics for summary.",
        ) from exc

    prompt = build_manager_summary_prompt(dashboard)
    try:
        return generate_text(prompt)
    except (OllamaTimeoutError, OllamaUnavailableError, OllamaResponseError) as exc:
        raise _handle_ollama_error(exc) from exc
