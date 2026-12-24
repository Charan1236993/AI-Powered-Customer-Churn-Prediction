"""Customer dataset upload API route (POST /customers/upload)."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from backend.dependencies import require_any_authenticated_role
from backend.services.upload_service import (
    MAX_UPLOAD_SIZE_BYTES,
    UploadValidationError,
    stage_and_validate_upload,
)
from database.db_connection import get_db
from database.models import UserRecord

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.post("/upload", status_code=status.HTTP_200_OK)
async def upload_customers(
    file: UploadFile = File(...),
    current_user: UserRecord = Depends(require_any_authenticated_role),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Accept CSV or XLSX file (<= 10 MB, <= 10,000 rows), validate, and stage temporarily."""
    try:
        # Read at most MAX_UPLOAD_SIZE_BYTES + 1 to enforce limit before full buffering.
        content = await file.read(MAX_UPLOAD_SIZE_BYTES + 1)
        if len(content) > MAX_UPLOAD_SIZE_BYTES:
            raise UploadValidationError("Uploaded file exceeds the maximum allowed size of 10 MB.")

        return stage_and_validate_upload(
            conn,
            user=current_user,
            file_name=file.filename,
            content=content,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save upload metadata.",
        ) from exc
    finally:
        await file.close()
