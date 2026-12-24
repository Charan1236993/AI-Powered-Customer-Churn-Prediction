"""Customer upload API validation, limit, duplicate, and staging tests.

Covers TC-004..TC-006, TC-025, TC-026, TC-035 and TDD-TC-016.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.bootstrap_manager import bootstrap_initial_manager
from backend.main import create_app
from backend.services.upload_service import (
    MAX_UPLOAD_RECORDS,
    MAX_UPLOAD_SIZE_BYTES,
    _staged_file_path,
    delete_staged_file,
)
from backend.services.user_service import create_user
from database.db_connection import get_connection, init_db
from database.models import UploadFormat, UserRole

TEST_SECRET = "upload-test-secret-key-at-least-32-characters!"
MANAGER_PW = "ManagerStrong!2026"
EMP_PW = "EmployeeStrong!2026"

BASE_ROW = {
    "customerID": "CUST-1001",
    "gender": "Female",
    "SeniorCitizen": 0,
    "Partner": "Yes",
    "Dependents": "No",
    "tenure": 12,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": "DSL",
    "OnlineSecurity": "Yes",
    "OnlineBackup": "No",
    "DeviceProtection": "No",
    "TechSupport": "No",
    "StreamingTV": "No",
    "StreamingMovies": "No",
    "Contract": "Month-to-month",
    "PaperlessBilling": "Yes",
    "PaymentMethod": "Electronic check",
    "MonthlyCharges": 55.25,
    "TotalCharges": 663.0,
}


def _to_csv_bytes(rows: list[dict]) -> bytes:
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8")


def _to_xlsx_bytes(rows: list[dict]) -> bytes:
    buf = io.BytesIO()
    pd.DataFrame(rows).to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


@pytest.fixture
def upload_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "upload_test.db"
    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()

    monkeypatch.setenv("CHURN_DB_PATH", str(db_path))
    monkeypatch.setenv("CHURN_UPLOAD_STAGING_DIR", str(staging_dir))
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")

    init_db(db_path)
    manager = bootstrap_initial_manager(
        full_name="Upload Manager",
        email="mgr@example.com",
        password=MANAGER_PW,
        db_path=db_path,
    )
    conn = get_connection(db_path)
    try:
        create_user(
            conn,
            actor=manager,
            full_name="Upload Employee",
            email="emp@example.com",
            password=EMP_PW,
            role=UserRole.RETENTION_EMPLOYEE,
        )
    finally:
        conn.close()

    client = TestClient(create_app())
    login_resp = client.post("/auth/login", json={"identifier": "emp@example.com", "password": EMP_PW})
    assert login_resp.status_code == 200
    emp_headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}
    return db_path, staging_dir, client, emp_headers


def test_upload_requires_authentication(upload_env) -> None:
    _, _, client, _ = upload_env
    resp = client.post(
        "/customers/upload",
        files={"file": ("valid.csv", _to_csv_bytes([BASE_ROW]), "text/csv")},
    )
    assert resp.status_code == 401


def test_upload_valid_csv_and_xlsx_stage_temporarily(upload_env) -> None:
    _, staging_dir, client, headers = upload_env

    # Valid CSV
    csv_resp = client.post(
        "/customers/upload",
        headers=headers,
        files={"file": ("customers.csv", _to_csv_bytes([BASE_ROW]), "text/csv")},
    )
    assert csv_resp.status_code == 200, csv_resp.text
    csv_body = csv_resp.json()
    assert csv_body["file_format"] == "CSV"
    assert csv_body["total_records"] == 1
    assert csv_body["valid_records"] == 1
    assert csv_body["invalid_records"] == 0
    assert csv_body["upload_status"] == "VALIDATED"
    staged_csv = _staged_file_path(csv_body["upload_id"], UploadFormat.CSV)
    assert staged_csv.exists()
    assert staging_dir.resolve() in staged_csv.parents

    # Valid XLSX
    xlsx_resp = client.post(
        "/customers/upload",
        headers=headers,
        files={
            "file": (
                "customers.xlsx",
                _to_xlsx_bytes([BASE_ROW]),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert xlsx_resp.status_code == 200, xlsx_resp.text
    xlsx_body = xlsx_resp.json()
    assert xlsx_body["file_format"] == "XLSX"
    assert xlsx_body["valid_records"] == 1
    assert _staged_file_path(xlsx_body["upload_id"], UploadFormat.XLSX).exists()

    delete_staged_file(csv_body["upload_id"], UploadFormat.CSV)
    delete_staged_file(xlsx_body["upload_id"], UploadFormat.XLSX)


def test_upload_rejects_unsupported_empty_oversize_overlimit_and_missing_cols(upload_env) -> None:
    _, _, client, headers = upload_env

    # Unsupported format (.txt)
    r_txt = client.post(
        "/customers/upload",
        headers=headers,
        files={"file": ("data.txt", b"hello", "text/plain")},
    )
    assert r_txt.status_code == 400

    # Empty file
    r_empty = client.post(
        "/customers/upload",
        headers=headers,
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert r_empty.status_code == 400

    # Exceeds 10 MB size limit
    oversize_bytes = b"a" * (MAX_UPLOAD_SIZE_BYTES + 10)
    r_big = client.post(
        "/customers/upload",
        headers=headers,
        files={"file": ("big.csv", oversize_bytes, "text/csv")},
    )
    assert r_big.status_code == 400
    assert "10 mb" in r_big.json()["detail"].lower()

    # Exceeds 10,000 rows limit
    too_many_rows = [dict(BASE_ROW, customerID=f"C-{i}") for i in range(MAX_UPLOAD_RECORDS + 1)]
    r_rows = client.post(
        "/customers/upload",
        headers=headers,
        files={"file": ("many.csv", _to_csv_bytes(too_many_rows), "text/csv")},
    )
    assert r_rows.status_code == 400
    assert "10000" in r_rows.json()["detail"]

    # Missing required columns
    missing_col_row = dict(BASE_ROW)
    missing_col_row.pop("Contract")
    r_cols = client.post(
        "/customers/upload",
        headers=headers,
        files={"file": ("missing.csv", _to_csv_bytes([missing_col_row]), "text/csv")},
    )
    assert r_cols.status_code == 400
    assert "contract" in r_cols.json()["detail"].lower()


def test_upload_validation_handles_duplicates_invalid_rows_and_blank_total_charges(upload_env) -> None:
    _, _, client, headers = upload_env

    valid_zero_tenure = dict(BASE_ROW, customerID="CUST-ZERO", tenure=0, TotalCharges=" ")
    dup_row = dict(BASE_ROW, customerID="CUST-1001")  # Duplicate of row 1 (first kept)
    bad_val_row = dict(BASE_ROW, customerID="CUST-BAD", MonthlyCharges="-5.0", Contract="Lifetime")
    bad_blank_tc = dict(BASE_ROW, customerID="CUST-BLANK-TC", tenure=4, TotalCharges=" ")

    resp = client.post(
        "/customers/upload",
        headers=headers,
        files={
            "file": (
                "mixed.csv",
                _to_csv_bytes([BASE_ROW, valid_zero_tenure, dup_row, bad_val_row, bad_blank_tc]),
                "text/csv",
            )
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total_records"] == 5
    assert body["valid_records"] == 2
    assert body["invalid_records"] == 3
    assert body["duplicate_count"] == 1
    assert body["duplicate_references"] == ["CUST-1001"]
    assert body["upload_status"] == "VALIDATED"
    assert "Pending Business Approval" in body["duplicate_rule_status"]
    assert len(body["validation_errors"]) == 3

    # All-invalid upload -> VALIDATION_FAILED, no staged file left behind
    all_bad_resp = client.post(
        "/customers/upload",
        headers=headers,
        files={"file": ("all_bad.csv", _to_csv_bytes([bad_val_row]), "text/csv")},
    )
    assert all_bad_resp.status_code == 200
    all_bad = all_bad_resp.json()
    assert all_bad["upload_status"] == "VALIDATION_FAILED"
    assert all_bad["valid_records"] == 0
    assert all_bad["invalid_records"] == 1
    assert not _staged_file_path(all_bad["upload_id"], UploadFormat.CSV).exists()
