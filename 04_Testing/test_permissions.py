"""Consolidated permission matrix and Module 6 integration edge-case tests.

Covers TDD Section 5 deliverable ``test_permissions.py``:
- Unauthenticated (401) and bad/expired/revoked/missing-jti token checks (401)
  across all 12 protected endpoints.
- Complete MANAGER and RETENTION_EMPLOYEE authorization matrix (403/200/201).
- Record-level ownership for prediction history and upload batches.
- Database error sanitization (TC-014).
- All-invalid batch rejection on POST /predict/batch.
- Bulk prediction failure fallback to per-row processing (TDD-TC-026).
- Staged temporary file TTL cleanup.
- Prediction history filtering and pagination.

All tests use isolated temporary SQLite databases and staging directories; the
live project database is never accessed or modified.
"""

from __future__ import annotations

import io
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import jwt
import pandas as pd
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.authentication import JWT_ALGORITHM, create_access_token, revoke_token
from backend.bootstrap_manager import bootstrap_initial_manager
from backend.main import create_app
from backend.services import prediction_service
from backend.services.upload_service import _staged_file_path, cleanup_expired_staged_files
from backend.services.user_service import create_user
from database.db_connection import get_connection, get_db, init_db
from database.models import UploadFormat, UserRole
from ml.predict import predict_single as real_predict_single
from ml.train_model import save_metrics_to_db

TEST_SECRET = "permissions-test-secret-key-at-least-32-chars!"
MANAGER_PW = "ManagerStrong!2026"
EMP_PW = "EmployeeStrong!2026"

SAMPLE_CUSTOMER = {
    "customer_reference": "PERM-0001",
    "gender": "Female",
    "senior_citizen": 0,
    "partner": "No",
    "dependents": "No",
    "tenure": 3,
    "phone_service": "Yes",
    "multiple_lines": "No",
    "internet_service": "Fiber optic",
    "online_security": "No",
    "online_backup": "No",
    "device_protection": "No",
    "tech_support": "No",
    "streaming_tv": "Yes",
    "streaming_movies": "No",
    "contract": "Month-to-month",
    "paperless_billing": "Yes",
    "payment_method": "Electronic check",
    "monthly_charges": 89.5,
    "total_charges": 268.5,
}

SAMPLE_CUSTOMER_LOW_RISK = dict(
    SAMPLE_CUSTOMER,
    customer_reference="PERM-LOW-1",
    tenure=70,
    internet_service="No",
    online_security="No internet service",
    online_backup="No internet service",
    device_protection="No internet service",
    tech_support="No internet service",
    streaming_tv="No internet service",
    streaming_movies="No internet service",
    contract="Two year",
    paperless_billing="No",
    payment_method="Bank transfer (automatic)",
    monthly_charges=20.0,
    total_charges=1400.0,
)


def _to_csv_bytes(rows: list[dict]) -> bytes:
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8")


def _login(client: TestClient, email: str, password: str) -> dict[str, Any]:
    resp = client.post("/auth/login", json={"identifier": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _protected_endpoint_specs(target_user_id: int) -> list[tuple[str, str, dict]]:
    """All 12 protected endpoints with minimal schema-valid payloads."""
    return [
        ("POST", "/auth/logout", {}),
        (
            "POST",
            "/customers/upload",
            {
                "files": {
                    "file": ("tiny.csv", io.BytesIO(_to_csv_bytes([SAMPLE_CUSTOMER])), "text/csv")
                }
            },
        ),
        ("POST", "/predict/single", {"json": SAMPLE_CUSTOMER}),
        ("POST", "/predict/batch", {"json": {"upload_id": 1}}),
        ("GET", "/predictions/history", {}),
        ("GET", "/dashboard/summary", {}),
        ("GET", "/model/metrics", {}),
        ("GET", "/users", {}),
        (
            "POST",
            "/users",
            {
                "json": {
                    "full_name": "Matrix User",
                    "email": "matrix.new@example.com",
                    "password": EMP_PW,
                    "role": "RETENTION_EMPLOYEE",
                }
            },
        ),
        ("PATCH", f"/users/{target_user_id}", {"json": {"full_name": "Updated Name"}}),
        ("PATCH", f"/users/{target_user_id}/deactivate", {}),
        ("GET", "/users/audit-logs", {}),
    ]


@pytest.fixture
def perm_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "perm_test.db"
    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()

    monkeypatch.setenv("CHURN_DB_PATH", str(db_path))
    monkeypatch.setenv("CHURN_UPLOAD_STAGING_DIR", str(staging_dir))
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")
    monkeypatch.delenv("JWT_ISSUER", raising=False)
    monkeypatch.delenv("JWT_AUDIENCE", raising=False)

    init_db(db_path)
    manager = bootstrap_initial_manager(
        full_name="Perm Manager",
        email="mgr@perm.local",
        password=MANAGER_PW,
        db_path=db_path,
    )
    conn = get_connection(db_path)
    try:
        emp1 = create_user(
            conn,
            actor=manager,
            full_name="Emp One",
            email="emp1@perm.local",
            password=EMP_PW,
            role=UserRole.RETENTION_EMPLOYEE,
        )
        emp2 = create_user(
            conn,
            actor=manager,
            full_name="Emp Two",
            email="emp2@perm.local",
            password=EMP_PW,
            role=UserRole.RETENTION_EMPLOYEE,
        )
    finally:
        conn.close()

    save_metrics_to_db(
        comparison={
            "LogisticRegression": {
                "accuracy": 0.805536,
                "precision": 0.657233,
                "recall": 0.558824,
                "f1_score": 0.604046,
                "roc_auc": 0.841957,
                "confusion_matrix": [[926, 109], [165, 209]],
            }
        },
        selected_model_name="LogisticRegression",
        db_path=db_path,
    )

    app = create_app()
    client = TestClient(app)
    mgr_login = _login(client, "mgr@perm.local", MANAGER_PW)
    emp1_login = _login(client, "emp1@perm.local", EMP_PW)
    emp2_login = _login(client, "emp2@perm.local", EMP_PW)

    return {
        "db_path": db_path,
        "staging_dir": staging_dir,
        "app": app,
        "client": client,
        "manager_id": manager.user_id,
        "emp1_id": emp1["user_id"],
        "emp2_id": emp2["user_id"],
        "mgr_token": mgr_login["access_token"],
        "emp1_token": emp1_login["access_token"],
        "emp2_token": emp2_login["access_token"],
    }


def test_all_protected_endpoints_reject_unauthenticated_401(perm_env) -> None:
    client: TestClient = perm_env["client"]
    for method, path, kwargs in _protected_endpoint_specs(perm_env["emp2_id"]):
        resp = client.request(method, path, **kwargs)
        assert resp.status_code == 401, f"Expected 401 for unauthenticated {method} {path}, got {resp.status_code}"


def test_all_protected_endpoints_reject_bad_tokens_401(perm_env) -> None:
    client: TestClient = perm_env["client"]
    db_path: Path = perm_env["db_path"]
    mgr_id: int = perm_env["manager_id"]

    now = datetime.now(timezone.utc)
    wrong_sig_token = jwt.encode(
        {
            "sub": str(mgr_id),
            "jti": "wrong-sig-jti",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        "completely-different-secret-key-at-least-32-chars!",
        algorithm=JWT_ALGORITHM,
    )
    expired_token = jwt.encode(
        {
            "sub": str(mgr_id),
            "jti": "expired-matrix-jti",
            "iat": int((now - timedelta(minutes=20)).timestamp()),
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        TEST_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    missing_jti_token = jwt.encode(
        {
            "sub": str(mgr_id),
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        TEST_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    revoked_bundle = create_access_token(mgr_id)
    conn = get_connection(db_path)
    try:
        revoke_token(conn, revoked_bundle["jti"], mgr_id, revoked_bundle["expires_at"])
    finally:
        conn.close()

    bad_tokens = {
        "malformed": "not.a.jwt",
        "wrong_signature": wrong_sig_token,
        "expired": expired_token,
        "missing_jti": missing_jti_token,
        "revoked": revoked_bundle["access_token"],
    }

    for token_kind, token_value in bad_tokens.items():
        headers = _bearer(token_value)
        for method, path, kwargs in _protected_endpoint_specs(perm_env["emp2_id"]):
            resp = client.request(method, path, headers=headers, **kwargs)
            assert resp.status_code == 401, (
                f"Expected 401 for {token_kind} token on {method} {path}, got {resp.status_code}"
            )


def test_complete_manager_and_employee_permission_matrix(perm_env) -> None:
    client: TestClient = perm_env["client"]
    mgr_h = _bearer(perm_env["mgr_token"])
    emp1_h = _bearer(perm_env["emp1_token"])
    emp2_h = _bearer(perm_env["emp2_token"])

    # Employee allowed on shared prediction & own history endpoints
    up_emp1 = client.post(
        "/customers/upload",
        headers=emp1_h,
        files={"file": ("emp1.csv", _to_csv_bytes([SAMPLE_CUSTOMER]), "text/csv")},
    )
    assert up_emp1.status_code == 200
    emp1_upload_id = up_emp1.json()["upload_id"]

    # Employee 2 cannot run Employee 1's upload batch
    assert (
        client.post("/predict/batch", headers=emp2_h, json={"upload_id": emp1_upload_id}).status_code
        == 403
    )

    assert (
        client.post(
            "/predict/batch",
            headers=emp1_h,
            json={"upload_id": emp1_upload_id, "include_explanation": False},
        ).status_code
        == 200
    )
    assert client.post("/predict/single", headers=emp1_h, json=SAMPLE_CUSTOMER).status_code == 200
    assert client.get("/predictions/history", headers=emp1_h).status_code == 200
    assert (
        client.get(f"/predictions/history?user_id={perm_env['emp2_id']}", headers=emp1_h).status_code
        == 403
    )

    # Employee denied (403) on ALL 7 Manager-only endpoints
    manager_only_for_emp = [
        ("GET", "/dashboard/summary", {}),
        ("GET", "/model/metrics", {}),
        ("GET", "/users", {}),
        (
            "POST",
            "/users",
            {
                "json": {
                    "full_name": "Denied",
                    "email": "denied@perm.local",
                    "password": EMP_PW,
                    "role": "RETENTION_EMPLOYEE",
                }
            },
        ),
        ("PATCH", f"/users/{perm_env['emp2_id']}", {"json": {"full_name": "Denied Edit"}}),
        ("PATCH", f"/users/{perm_env['emp2_id']}/deactivate", {}),
        ("GET", "/users/audit-logs", {}),
    ]
    for method, path, kwargs in manager_only_for_emp:
        resp = client.request(method, path, headers=emp1_h, **kwargs)
        assert resp.status_code == 403, f"Expected 403 for employee on {method} {path}, got {resp.status_code}"

    # Manager allowed across Manager-only and shared endpoints
    assert client.get("/dashboard/summary", headers=mgr_h).status_code == 200
    assert client.get("/model/metrics", headers=mgr_h).status_code == 200
    assert client.get("/users", headers=mgr_h).status_code == 200
    assert client.get("/users/audit-logs", headers=mgr_h).status_code == 200
    assert client.get("/predictions/history", headers=mgr_h).status_code == 200

    created = client.post(
        "/users",
        headers=mgr_h,
        json={
            "full_name": "Created By Mgr",
            "email": "created.mgr@perm.local",
            "password": EMP_PW,
            "role": "RETENTION_EMPLOYEE",
        },
    )
    assert created.status_code == 201
    new_id = created.json()["user_id"]
    assert client.patch(f"/users/{new_id}", headers=mgr_h, json={"full_name": "Renamed"}).status_code == 200
    assert client.patch(f"/users/{new_id}/deactivate", headers=mgr_h).status_code == 200


def test_database_error_returns_sanitized_500_without_internals(perm_env) -> None:
    app = perm_env["app"]
    client: TestClient = perm_env["client"]
    db_path: Path = perm_env["db_path"]
    mgr_h = _bearer(perm_env["mgr_token"])

    sentinel = "SECRET_SQLITE_INTERNAL_PATH_XYZ"

    class _FailingConn:
        def __init__(self, real_conn: sqlite3.Connection, fail_after_auth: bool) -> None:
            self._real = real_conn
            self._fail_after_auth = fail_after_auth
            self._calls = 0

        def execute(self, sql: str, *args, **kwargs):
            self._calls += 1
            if not self._fail_after_auth:
                raise sqlite3.OperationalError(sentinel)
            # Let token revocation + active-user auth lookups succeed, then fail route query.
            if "FROM revoked_tokens" in sql or "FROM users WHERE user_id = ?" in sql:
                return self._real.execute(sql, *args, **kwargs)
            raise sqlite3.OperationalError(sentinel)

        def close(self) -> None:
            self._real.close()

        @property
        def in_transaction(self) -> bool:
            return self._real.in_transaction

    # 1. Login DB failure
    def _fail_login_db():
        real = get_connection(db_path)
        try:
            yield _FailingConn(real, fail_after_auth=False)
        finally:
            real.close()

    app.dependency_overrides[get_db] = _fail_login_db
    r_login = client.post("/auth/login", json={"identifier": "mgr@perm.local", "password": MANAGER_PW})
    assert r_login.status_code == 500
    assert sentinel not in r_login.text

    # 2. Authenticated route DB failures
    def _fail_route_db():
        real = get_connection(db_path)
        try:
            yield _FailingConn(real, fail_after_auth=True)
        finally:
            real.close()

    app.dependency_overrides[get_db] = _fail_route_db
    protected_calls = [
        ("POST", "/customers/upload", {"files": {"file": ("a.csv", _to_csv_bytes([SAMPLE_CUSTOMER]), "text/csv")}}),
        ("POST", "/predict/single", {"json": SAMPLE_CUSTOMER}),
        ("GET", "/predictions/history", {}),
        ("GET", "/dashboard/summary", {}),
        ("GET", "/model/metrics", {}),
        ("GET", "/users", {}),
        ("GET", "/users/audit-logs", {}),
    ]
    for method, path, kwargs in protected_calls:
        resp = client.request(method, path, headers=mgr_h, **kwargs)
        assert resp.status_code == 500, f"Expected 500 for {method} {path}, got {resp.status_code}"
        assert sentinel not in resp.text
        assert "traceback" not in resp.text.lower()

    app.dependency_overrides.clear()


def test_all_invalid_batch_cannot_generate_predictions(perm_env) -> None:
    client: TestClient = perm_env["client"]
    db_path: Path = perm_env["db_path"]
    emp1_h = _bearer(perm_env["emp1_token"])

    invalid_rows = [
        dict(SAMPLE_CUSTOMER, customer_reference="BAD-1", monthly_charges=-10.0),
        dict(SAMPLE_CUSTOMER, customer_reference="BAD-2", contract="InvalidContract"),
    ]
    up = client.post(
        "/customers/upload",
        headers=emp1_h,
        files={"file": ("all_bad.csv", _to_csv_bytes(invalid_rows), "text/csv")},
    )
    assert up.status_code == 200
    body = up.json()
    assert body["upload_status"] == "VALIDATION_FAILED"
    assert body["valid_records"] == 0
    upload_id = body["upload_id"]

    batch = client.post("/predict/batch", headers=emp1_h, json={"upload_id": upload_id})
    assert batch.status_code == 400
    assert "no valid records" in batch.json()["detail"].lower()

    conn = get_connection(db_path)
    try:
        cnt = conn.execute("SELECT COUNT(*) FROM prediction_history").fetchone()[0]
        assert cnt == 0
    finally:
        conn.close()


def test_bulk_prediction_failure_falls_back_per_row_and_records_failures(
    perm_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client: TestClient = perm_env["client"]
    db_path: Path = perm_env["db_path"]
    emp1_h = _bearer(perm_env["emp1_token"])

    rows = [
        dict(SAMPLE_CUSTOMER, customer_reference="FB-1"),
        dict(SAMPLE_CUSTOMER, customer_reference="FB-FAIL"),
        dict(SAMPLE_CUSTOMER, customer_reference="FB-3"),
    ]
    up = client.post(
        "/customers/upload",
        headers=emp1_h,
        files={"file": ("fallback.csv", _to_csv_bytes(rows), "text/csv")},
    )
    assert up.status_code == 200
    upload_id = up.json()["upload_id"]
    staged = _staged_file_path(upload_id, UploadFormat.CSV)
    assert staged.exists()

    def _boom_bulk(*args, **kwargs):
        raise RuntimeError("simulated bulk predictor failure")

    def _selective_single(customer_data, *args, **kwargs):
        if customer_data.get("customer_reference") == "FB-FAIL":
            raise RuntimeError("simulated per-row prediction failure")
        return real_predict_single(customer_data, *args, **kwargs)

    monkeypatch.setattr(prediction_service, "predict_dataframe", _boom_bulk)
    monkeypatch.setattr(prediction_service, "predict_single", _selective_single)

    resp = client.post(
        "/predict/batch",
        headers=emp1_h,
        json={"upload_id": upload_id, "include_explanation": False},
    )
    assert resp.status_code == 200, resp.text
    result = resp.json()
    assert result["upload_status"] == "PARTIAL_SUCCESS"
    assert result["total_records"] == 3
    assert result["valid_records"] == 3
    assert result["invalid_records"] == 0
    assert result["successful_records"] == 2
    assert result["failed_records"] == 1
    assert len(result["processing_errors"]) == 1
    assert result["processing_errors"][0]["error_type"] == "prediction_error"
    assert result["processing_errors"][0]["customer_reference"] == "FB-FAIL"
    assert not staged.exists()

    conn = get_connection(db_path)
    try:
        saved_refs = {
            r["customer_reference"]
            for r in conn.execute("SELECT customer_reference FROM prediction_history").fetchall()
        }
        assert saved_refs == {"FB-1", "FB-3"}
    finally:
        conn.close()


def test_cleanup_expired_staged_files_removes_only_stale_files(perm_env) -> None:
    staging_dir: Path = perm_env["staging_dir"]
    stale_file = staging_dir / "upload_stale.csv"
    fresh_file = staging_dir / "upload_fresh.xlsx"
    stale_file.write_text("old", encoding="utf-8")
    fresh_file.write_text("new", encoding="utf-8")

    two_hours_ago = time.time() - 7200
    os.utime(stale_file, (two_hours_ago, two_hours_ago))

    removed = cleanup_expired_staged_files(max_age_minutes=30)
    assert removed == 1
    assert not stale_file.exists()
    assert fresh_file.exists()


def test_prediction_history_filters_and_pagination(perm_env) -> None:
    client: TestClient = perm_env["client"]
    mgr_h = _bearer(perm_env["mgr_token"])
    emp1_h = _bearer(perm_env["emp1_token"])
    emp2_h = _bearer(perm_env["emp2_token"])

    # Emp1: 1 single high/med-risk + 1 batch of 2 records (one low-risk, one high/med-risk)
    s1 = client.post("/predict/single", headers=emp1_h, json=SAMPLE_CUSTOMER)
    assert s1.status_code == 200
    low_risk_ref = SAMPLE_CUSTOMER_LOW_RISK["customer_reference"]

    up = client.post(
        "/customers/upload",
        headers=emp1_h,
        files={
            "file": (
                "hist_filter.csv",
                _to_csv_bytes(
                    [
                        SAMPLE_CUSTOMER_LOW_RISK,
                        dict(SAMPLE_CUSTOMER, customer_reference="PERM-BATCH-2"),
                    ]
                ),
                "text/csv",
            )
        },
    )
    assert up.status_code == 200
    batch_id = up.json()["upload_id"]
    b_res = client.post(
        "/predict/batch",
        headers=emp1_h,
        json={"upload_id": batch_id, "include_explanation": False},
    )
    assert b_res.status_code == 200

    # Emp2: 1 single prediction
    s2 = client.post(
        "/predict/single",
        headers=emp2_h,
        json=dict(SAMPLE_CUSTOMER, customer_reference="EMP2-ONLY-1"),
    )
    assert s2.status_code == 200
    low_risk_category = next(
        p["risk_category"]
        for p in b_res.json()["predictions"]
        if p["customer_reference"] == low_risk_ref
    )

    # Manager sees all 4, filters accurately, and paginates
    all_mgr = client.get("/predictions/history", headers=mgr_h).json()
    assert all_mgr["total"] == 4

    by_batch = client.get(f"/predictions/history?batch_id={batch_id}", headers=mgr_h).json()
    assert by_batch["total"] == 2

    by_ref = client.get("/predictions/history?customer_reference=EMP2-ONLY-1", headers=mgr_h).json()
    assert by_ref["total"] == 1
    assert by_ref["predictions"][0]["user_id"] == perm_env["emp2_id"]

    by_risk = client.get(f"/predictions/history?risk_category={low_risk_category}", headers=mgr_h).json()
    assert by_risk["total"] >= 1
    assert all(p["risk_category"] == low_risk_category for p in by_risk["predictions"])

    by_user = client.get(f"/predictions/history?user_id={perm_env['emp2_id']}", headers=mgr_h).json()
    assert by_user["total"] == 1

    page1 = client.get("/predictions/history?limit=2&offset=0", headers=mgr_h).json()
    page2 = client.get("/predictions/history?limit=2&offset=2", headers=mgr_h).json()
    assert page1["total"] == 4 and len(page1["predictions"]) == 2
    assert page2["total"] == 4 and len(page2["predictions"]) == 2
    ids_p1 = {p["prediction_id"] for p in page1["predictions"]}
    ids_p2 = {p["prediction_id"] for p in page2["predictions"]}
    assert ids_p1.isdisjoint(ids_p2)

    # Employee 1 cannot see Employee 2's record even via customer_reference filter
    emp1_search_emp2 = client.get("/predictions/history?customer_reference=EMP2-ONLY-1", headers=emp1_h).json()
    assert emp1_search_emp2["total"] == 0
    emp1_own_batch = client.get(f"/predictions/history?batch_id={batch_id}", headers=emp1_h).json()
    assert emp1_own_batch["total"] == 2
