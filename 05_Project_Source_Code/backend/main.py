"""FastAPI application entry point assembling all TDD Section 11.2 routers."""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

SOURCE_ROOT = Path(__file__).resolve().parent.parent
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.routes import ai, audit_logs, auth, customers, dashboard, model, predictions, users
from backend.services.upload_service import cleanup_expired_staged_files
from database.db_connection import init_db


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite schema and purge abandoned staged upload files on startup."""
    init_db()
    cleanup_expired_staged_files()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI-Powered Customer Churn Prediction & Retention System API",
        version="1.0.0",
        description=(
            "Decision-support REST API aligned with BRD V1.1, FRD V1.2, and TDD V1.4. "
            "Risk thresholds, data retention, duplicate-record handling, and ML "
            "acceptance targets remain pending formal stakeholder approval."
        ),
        lifespan=lifespan,
    )

    # Register routers in conflict-free order (audit_logs before users so
    # /users/audit-logs resolves unambiguously ahead of /users/{user_id}).
    app.include_router(auth.router)
    app.include_router(audit_logs.router)
    app.include_router(users.router)
    app.include_router(customers.router)
    app.include_router(predictions.router)
    app.include_router(dashboard.router)
    app.include_router(model.router)
    app.include_router(ai.router)

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        _ = (request, exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected internal server error occurred."},
        )

    return app


app = create_app()
