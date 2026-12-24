"""Customer dataset upload validation, temporary staging, and cleanup service.

Aligned with FRD V1.2 (FR-003, FR-004, Section 7) and TDD V1.4 (Sections 9.1-9.6).
Approved defaults applied:
- First-occurrence duplicate customer_reference rule within the same upload.
  (Pending formal stakeholder confirmation per TDD Section 16.3.)
- Separate upload -> batch prediction API workflow using temporary staging.
- Raw uploaded files are NOT permanently retained.
"""

from __future__ import annotations

import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd

from database.db_connection import transaction, utc_now_iso
from database.models import UploadFormat, UploadHistoryRecord, UploadStatus, UserRecord
from ml.preprocess import (
    ALLOWED_CATEGORIES,
    FEATURE_COLUMNS,
    IDENTIFIER_COLUMN,
    SOURCE_TO_INTERNAL_COLUMNS,
    TARGET_COLUMN,
)

MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB (FR-003, TDD 9.2)
MAX_UPLOAD_RECORDS = 10_000               # 10,000 rows (FR-003, TDD 9.2)
ALLOWED_EXTENSIONS: dict[str, UploadFormat] = {
    ".csv": UploadFormat.CSV,
    ".xlsx": UploadFormat.XLSX,
}

DEFAULT_STAGING_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "_staging"
DEFAULT_STAGED_FILE_TTL_MINUTES = 60

_SOURCE_LOOKUP_LOWER = {k.lower(): v for k, v in SOURCE_TO_INTERNAL_COLUMNS.items()}
_INTERNAL_LOOKUP_LOWER = {v.lower(): v for v in SOURCE_TO_INTERNAL_COLUMNS.values()}
_NON_EMPTY_INT_RE = re.compile(r"^-?\d+(\.0+)?$")


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails format, size, structure, or row-limit checks."""


class UploadNotFoundError(LookupError):
    """Raised when an upload_history record or its staged file does not exist."""


def get_staging_dir() -> Path:
    env_dir = os.getenv("CHURN_UPLOAD_STAGING_DIR")
    path = Path(env_dir.strip()) if env_dir and env_dir.strip() else DEFAULT_STAGING_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def _staged_file_path(upload_id: int, file_format: UploadFormat) -> Path:
    ext = ".csv" if file_format == UploadFormat.CSV else ".xlsx"
    staging_root = get_staging_dir()
    candidate = (staging_root / f"upload_{upload_id}{ext}").resolve()
    if staging_root not in candidate.parents:
        raise UploadValidationError("Invalid staging file path.")
    return candidate


def delete_staged_file(upload_id: int, file_format: UploadFormat | str | None = None) -> bool:
    """Safely remove temporary staged upload file(s) if present."""
    removed = False
    formats: list[UploadFormat]
    if file_format is None:
        formats = [UploadFormat.CSV, UploadFormat.XLSX]
    else:
        fmt = file_format if isinstance(file_format, UploadFormat) else UploadFormat(file_format)
        formats = [fmt]

    for fmt in formats:
        path = _staged_file_path(upload_id, fmt)
        try:
            if path.exists():
                path.unlink()
                removed = True
        except OSError:
            pass
    return removed


def cleanup_expired_staged_files(max_age_minutes: int | None = None) -> int:
    """Delete abandoned temporary staged files older than the configured TTL."""
    ttl = max_age_minutes
    if ttl is None:
        raw_ttl = os.getenv("STAGED_FILE_TTL_MINUTES", str(DEFAULT_STAGED_FILE_TTL_MINUTES))
        try:
            ttl = max(1, int(raw_ttl))
        except ValueError:
            ttl = DEFAULT_STAGED_FILE_TTL_MINUTES

    cutoff = datetime.now(timezone.utc) - timedelta(minutes=ttl)
    staging_root = get_staging_dir()
    removed = 0
    for item in staging_root.iterdir():
        if item.is_file() and item.suffix.lower() in ALLOWED_EXTENSIONS:
            mtime = datetime.fromtimestamp(item.stat().st_mtime, tz=timezone.utc)
            if mtime < cutoff:
                try:
                    item.unlink()
                    removed += 1
                except OSError:
                    pass
    return removed


def _sanitize_file_name(file_name: str | None) -> str:
    base = Path(file_name or "").name.strip()
    if not base:
        raise UploadValidationError("Uploaded filename is missing.")
    return base


def _detect_format(file_name: str) -> UploadFormat:
    ext = Path(file_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadValidationError("Unsupported file format. Only CSV (.csv) and Excel (.xlsx) files are allowed.")
    return ALLOWED_EXTENSIONS[ext]


def _canonicalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename_map: dict[Any, str] = {}
    for col in df.columns:
        raw = str(col).strip()
        key = raw.lower()
        if raw in SOURCE_TO_INTERNAL_COLUMNS:
            rename_map[col] = SOURCE_TO_INTERNAL_COLUMNS[raw]
        elif key in _INTERNAL_LOOKUP_LOWER:
            rename_map[col] = _INTERNAL_LOOKUP_LOWER[key]
        elif key in _SOURCE_LOOKUP_LOWER:
            rename_map[col] = _SOURCE_LOOKUP_LOWER[key]
        else:
            rename_map[col] = raw

    renamed = df.rename(columns=rename_map)
    if renamed.columns.duplicated().any():
        dups = renamed.columns[renamed.columns.duplicated()].tolist()
        raise UploadValidationError(f"Duplicate columns detected after header mapping: {dups}")
    return renamed


def _read_upload_bytes(content: bytes, file_format: UploadFormat) -> pd.DataFrame:
    if not content:
        raise UploadValidationError("Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise UploadValidationError("Uploaded file exceeds the maximum allowed size of 10 MB.")

    try:
        if file_format == UploadFormat.CSV:
            df = pd.read_csv(BytesIO(content), dtype=str, keep_default_na=False)
        else:
            df = pd.read_excel(BytesIO(content), engine="openpyxl", dtype=str, keep_default_na=False)
    except Exception as exc:
        raise UploadValidationError(
            f"Unable to parse uploaded {file_format.value} file. Please verify file integrity."
        ) from exc

    if df.empty:
        raise UploadValidationError("Uploaded file contains no customer records.")
    if len(df) > MAX_UPLOAD_RECORDS:
        raise UploadValidationError(
            f"Uploaded file contains {len(df)} records, exceeding the maximum limit of {MAX_UPLOAD_RECORDS}."
        )
    return df


def _validate_single_row(raw_row: dict[str, str], row_number: int) -> tuple[dict[str, Any] | None, list[str]]:
    """Validate one raw string-typed row against approved Telco schema rules."""
    errors: list[str] = []
    parsed: dict[str, Any] = {}

    customer_ref = str(raw_row.get(IDENTIFIER_COLUMN, "")).strip()
    if not customer_ref:
        errors.append("customer_reference is required.")
    parsed[IDENTIFIER_COLUMN] = customer_ref

    # senior_citizen: integer 0 or 1
    senior_raw = str(raw_row.get("senior_citizen", "")).strip()
    if not senior_raw:
        errors.append("senior_citizen is required.")
    elif not _NON_EMPTY_INT_RE.match(senior_raw) or int(float(senior_raw)) not in (0, 1):
        errors.append(f"Invalid senior_citizen value '{senior_raw}' (expected 0 or 1).")
    else:
        parsed["senior_citizen"] = int(float(senior_raw))

    # tenure: non-negative integer
    tenure_raw = str(raw_row.get("tenure", "")).strip()
    tenure_val: int | None = None
    if not tenure_raw:
        errors.append("tenure is required.")
    elif not _NON_EMPTY_INT_RE.match(tenure_raw):
        errors.append(f"Invalid tenure value '{tenure_raw}' (expected non-negative integer).")
    else:
        t_int = int(float(tenure_raw))
        if t_int < 0:
            errors.append(f"Invalid tenure value '{tenure_raw}' (must be >= 0).")
        else:
            tenure_val = t_int
            parsed["tenure"] = t_int

    # monthly_charges: non-negative finite float
    mc_raw = str(raw_row.get("monthly_charges", "")).strip()
    if not mc_raw:
        errors.append("monthly_charges is required.")
    else:
        try:
            mc_val = float(mc_raw)
            if not pd.notna(mc_val) or mc_val in (float("inf"), float("-inf")) or mc_val < 0.0:
                errors.append(f"Invalid monthly_charges value '{mc_raw}' (must be >= 0).")
            else:
                parsed["monthly_charges"] = mc_val
        except ValueError:
            errors.append(f"Invalid monthly_charges value '{mc_raw}' (expected numeric).")

    # total_charges: blank explicitly mapped to 0.0 ONLY when tenure == 0
    tc_raw = str(raw_row.get("total_charges", "")).strip()
    if not tc_raw:
        if tenure_val == 0:
            parsed["total_charges"] = 0.0
        else:
            errors.append("total_charges is blank for a record with tenure > 0 or invalid tenure.")
    else:
        try:
            tc_val = float(tc_raw)
            if not pd.notna(tc_val) or tc_val in (float("inf"), float("-inf")) or tc_val < 0.0:
                errors.append(f"Invalid total_charges value '{tc_raw}' (must be >= 0).")
            else:
                parsed["total_charges"] = tc_val
        except ValueError:
            errors.append(f"Invalid total_charges value '{tc_raw}' (expected numeric).")

    # 15 categorical columns
    for col, allowed in ALLOWED_CATEGORIES.items():
        val = str(raw_row.get(col, "")).strip()
        if not val:
            errors.append(f"{col} is required.")
        elif val not in allowed:
            errors.append(f"Unsupported value '{val}' for {col}.")
        else:
            parsed[col] = val

    if errors:
        return None, errors
    return parsed, []


def validate_uploaded_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Validate schema, duplicate references (first-occurrence kept), and row values."""
    mapped = _canonicalize_columns(df)

    required = [IDENTIFIER_COLUMN, *FEATURE_COLUMNS]
    missing_cols = [col for col in required if col not in mapped.columns]
    if missing_cols:
        raise UploadValidationError(f"Missing required columns: {missing_cols}")

    # Ignore any target column if present; never feed target into prediction.
    if TARGET_COLUMN in mapped.columns:
        mapped = mapped.drop(columns=[TARGET_COLUMN])

    total_records = int(len(mapped))
    valid_records_list: list[dict[str, Any]] = []
    valid_row_numbers: list[int] = []
    duplicate_references: list[str] = []
    validation_errors: list[dict[str, Any]] = []
    seen_references: set[str] = set()
    invalid_count = 0

    for idx, row_series in enumerate(mapped.to_dict(orient="records"), start=1):
        ref = str(row_series.get(IDENTIFIER_COLUMN, "")).strip()
        if ref and ref in seen_references:
            invalid_count += 1
            duplicate_references.append(ref)
            validation_errors.append(
                {
                    "row_number": idx,
                    "customer_reference": ref,
                    "error_type": "duplicate_customer_reference",
                    "errors": [
                        "Duplicate customer_reference within the same upload "
                        "(first occurrence retained; duplicate excluded)."
                    ],
                }
            )
            continue

        if ref:
            seen_references.add(ref)

        parsed_row, row_errors = _validate_single_row(row_series, idx)
        if row_errors or parsed_row is None:
            invalid_count += 1
            validation_errors.append(
                {
                    "row_number": idx,
                    "customer_reference": ref or None,
                    "error_type": "validation_error",
                    "errors": row_errors,
                }
            )
            continue

        valid_records_list.append(parsed_row)
        valid_row_numbers.append(idx)

    return {
        "total_records": total_records,
        "valid_records": len(valid_records_list),
        "invalid_records": invalid_count,
        "duplicate_references": duplicate_references,
        "duplicate_count": len(duplicate_references),
        "validation_errors": validation_errors,
        "valid_rows": valid_records_list,
        "valid_row_numbers": valid_row_numbers,
        "duplicate_rule_status": "Pending Business Approval (first occurrence retained)",
    }


def stage_and_validate_upload(
    conn: sqlite3.Connection,
    *,
    user: UserRecord,
    file_name: str | None,
    content: bytes,
) -> dict[str, Any]:
    """Validate uploaded CSV/XLSX bytes, record upload_history, and stage temporarily."""
    safe_name = _sanitize_file_name(file_name)
    file_format = _detect_format(safe_name)
    file_size = len(content)

    raw_df = _read_upload_bytes(content, file_format)
    validation = validate_uploaded_dataframe(raw_df)

    total_records = validation["total_records"]
    valid_records = validation["valid_records"]
    invalid_records = validation["invalid_records"]
    has_valid_rows = valid_records > 0

    initial_status = UploadStatus.VALIDATED if has_valid_rows else UploadStatus.VALIDATION_FAILED
    initial_failed = invalid_records if has_valid_rows else total_records
    now = utc_now_iso()

    with transaction(conn, immediate=True):
        cursor = conn.execute(
            """
            INSERT INTO upload_history (
                user_id, file_name, file_format, file_size_bytes,
                total_records, valid_records, invalid_records,
                successful_records, failed_records, upload_status, uploaded_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
            """,
            (
                user.user_id,
                safe_name,
                file_format.value,
                file_size,
                total_records,
                valid_records,
                invalid_records,
                initial_failed,
                initial_status.value,
                now,
            ),
        )
        upload_id = int(cursor.lastrowid)

    # Only stage files with eligible valid rows; never permanently retain raw uploads.
    if has_valid_rows:
        staged_path = _staged_file_path(upload_id, file_format)
        try:
            staged_path.write_bytes(content)
        except OSError:
            with transaction(conn, immediate=True):
                conn.execute(
                    """
                    UPDATE upload_history
                    SET upload_status = ?, successful_records = 0, failed_records = ?
                    WHERE upload_id = ?
                    """,
                    (UploadStatus.FAILED.value, total_records, upload_id),
                )
            raise

    return {
        "upload_id": upload_id,
        "file_name": safe_name,
        "file_format": file_format.value,
        "file_size_bytes": file_size,
        "total_records": total_records,
        "valid_records": valid_records,
        "invalid_records": invalid_records,
        "duplicate_count": validation["duplicate_count"],
        "duplicate_references": validation["duplicate_references"],
        "duplicate_rule_status": validation["duplicate_rule_status"],
        "validation_errors": validation["validation_errors"],
        "upload_status": initial_status.value,
        "uploaded_at": now,
    }


def get_upload_record(conn: sqlite3.Connection, upload_id: int) -> UploadHistoryRecord:
    row = conn.execute(
        "SELECT * FROM upload_history WHERE upload_id = ? LIMIT 1",
        (upload_id,),
    ).fetchone()
    if row is None:
        raise UploadNotFoundError("Upload record not found.")
    return UploadHistoryRecord.from_row(row)


def load_staged_upload_dataframe(upload: UploadHistoryRecord) -> pd.DataFrame:
    """Read raw bytes back from the temporary staged file for batch prediction."""
    path = _staged_file_path(upload.upload_id, upload.file_format)
    if not path.exists():
        raise UploadNotFoundError("Staged upload file is no longer available.")
    content = path.read_bytes()
    return _read_upload_bytes(content, upload.file_format)
