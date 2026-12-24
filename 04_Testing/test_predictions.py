"""End-to-end API tests for single/batch predictions, history, dashboard, and metrics.

Covers TC-003, TC-007..TC-013, TC-035..TC-037 and TDD-TC-017, TDD-TC-018,
TDD-TC-025..TDD-TC-028.
"""

from __future__ import annotations

import io
import sqlite3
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
from backend.services import prediction_service
from backend.services.upload_service import _staged_file_path
from backend.services.user_service import create_user
from database.db_connection import get_connection, init_db
from database.models import UploadFormat, UserRole
from ml.explainability import NON_CAUSAL_DISCLAIMER
from ml.train_model import save_metrics_to_db

TEST_SECRET = "pred-api-test-secret-key-at-least-32-chars!"
MANAGER_PW = "ManagerStrong!2026"
EMP_PW = "EmployeeStrong!2026"

SAMPLE_CUSTOMER = {
    "customer_reference": "PRED-0001",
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


def _to_csv_bytes(rows: list[dict]) -> bytes:
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8")


def _to_xlsx_bytes(rows: list[dict]) -> bytes:
    buf = io.BytesIO()
    pd.DataFrame(rows).to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/auth/login", json={"identifier": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def api_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "pred_api.db"
    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()

    monkeypatch.setenv("CHURN_DB_PATH", str(db_path))
    monkeypatch.setenv("CHURN_UPLOAD_STAGING_DIR", str(staging_dir))
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")

    init_db(db_path)
    manager = bootstrap_initial_manager(
        full_name="Dash Manager",
        email="mgr@example.com",
        password=MANAGER_PW,
        db_path=db_path,
    )
    conn = get_connection(db_path)
    try:
        emp1 = create_user(
            conn,
            actor=manager,
            full_name="Emp One",
            email="emp1@example.com",
            password=EMP_PW,
            role=UserRole.RETENTION_EMPLOYEE,
        )
        emp2 = create_user(
            conn,
            actor=manager,
            full_name="Emp Two",
            email="emp2@example.com",
            password=EMP_PW,
            role=UserRole.RETENTION_EMPLOYEE,
        )
    finally:
        conn.close()

    # Seed model_metrics table without retraining
    save_metrics_to_db(
        comparison={
            "LogisticRegression": {
                "accuracy": 0.805536,
                "precision": 0.657233,
                "recall": 0.558824,
                "f1_score": 0.604046,
                "roc_auc": 0.841957,
                "confusion_matrix": [[926, 109], [165, 209]],
            },
            "XGBoost": {
                "accuracy": 0.807665,
                "precision": 0.665595,
                "recall": 0.553476,
                "f1_score": 0.604380,
                "roc_auc": 0.846666,
                "confusion_matrix": [[931, 104], [167, 207]],
            },
        },
        selected_model_name="LogisticRegression",
        db_path=db_path,
    )

    client = TestClient(create_app())
    return {
        "db_path": db_path,
        "staging_dir": staging_dir,
        "client": client,
        "mgr_headers": _login(client, "mgr@example.com", MANAGER_PW),
        "emp1_headers": _login(client, "emp1@example.com", EMP_PW),
        "emp2_headers": _login(client, "emp2@example.com", EMP_PW),
        "emp1_id": emp1["user_id"],
        "emp2_id": emp2["user_id"],
    }


def test_dashboard_empty_state_and_model_metrics_permissions(api_env) -> None:
    client = api_env["client"]
    mgr_h = api_env["mgr_headers"]
    emp_h = api_env["emp1_headers"]

    # Unauthenticated / employee denied on Manager-only routes
    assert client.get("/dashboard/summary").status_code == 401
    assert client.get("/dashboard/summary", headers=emp_h).status_code == 403
    assert client.get("/model/metrics").status_code == 401
    assert client.get("/model/metrics", headers=emp_h).status_code == 403

    # Empty dashboard state returns zeros cleanly
    dash = client.get("/dashboard/summary", headers=mgr_h)
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_customers"] == 0
    assert d["total_predictions"] == 0
    assert d["churn_rate"] == 0.0
    assert d["risk_distribution"] == {"Low": 0, "Medium": 0, "High": 0}
    assert d["risk_thresholds"]["status"] == "Pending Business Approval"

    # Model metrics endpoint exposes saved metrics (no retraining)
    metrics_resp = client.get("/model/metrics", headers=mgr_h)
    assert metrics_resp.status_code == 200
    m = metrics_resp.json()
    assert m["selected_model"] == "LogisticRegression"
    assert m["ml_acceptance_thresholds_status"] == "Pending Business Approval"
    assert len(m["models"]) == 2
    assert m["models"][0]["is_selected"] is True


def test_single_prediction_persists_and_validates(api_env) -> None:
    client = api_env["client"]
    emp1_h = api_env["emp1_headers"]
    db_path = api_env["db_path"]

    # Missing customer_reference rejected
    no_ref = dict(SAMPLE_CUSTOMER)
    no_ref.pop("customer_reference")
    assert client.post("/predict/single", headers=emp1_h, json=no_ref).status_code == 400

    # Valid single prediction
    resp = client.post("/predict/single", headers=emp1_h, json=SAMPLE_CUSTOMER)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["customer_reference"] == "PRED-0001"
    assert body["predicted_class"] in {"Yes", "No"}
    assert body["predicted_label"] == ("Churn" if body["predicted_class"] == "Yes" else "No Churn")
    assert 0.0 <= body["churn_probability"] <= 1.0
    assert body["risk_category"] in {"Low", "Medium", "High"}
    assert body["risk_thresholds"]["status"] == "Pending Business Approval"
    assert body["batch_id"] is None
    assert body["explanation"]["disclaimer"] == NON_CAUSAL_DISCLAIMER
    assert len(body["explanation"]["factors"]) == 5

    # Verify DB persistence & FK links
    conn = get_connection(db_path)
    try:
        ph = conn.execute(
            "SELECT * FROM prediction_history WHERE prediction_id = ?", (body["prediction_id"],)
        ).fetchone()
        assert ph is not None
        assert ph["customer_id"] == body["customer_id"]
        assert ph["batch_id"] is None
    finally:
        conn.close()


def test_batch_partial_processing_duplicates_ownership_and_cleanup(api_env) -> None:
    client = api_env["client"]
    emp1_h = api_env["emp1_headers"]
    emp2_h = api_env["emp2_headers"]
    mgr_h = api_env["mgr_headers"]
    db_path = api_env["db_path"]

    row_valid_1 = dict(SAMPLE_CUSTOMER, customer_reference="B-001")
    row_valid_2 = dict(SAMPLE_CUSTOMER, customer_reference="B-002", tenure=60, contract="Two year", total_charges=5370.0)
    row_dup = dict(SAMPLE_CUSTOMER, customer_reference="B-001")  # Duplicate excluded
    row_invalid = dict(SAMPLE_CUSTOMER, customer_reference="B-BAD", monthly_charges=-1.0)

    # Employee 1 uploads mixed CSV
    up_resp = client.post(
        "/customers/upload",
        headers=emp1_h,
        files={
            "file": (
                "mixed_batch.csv",
                _to_csv_bytes([row_valid_1, row_valid_2, row_dup, row_invalid]),
                "text/csv",
            )
        },
    )
    assert up_resp.status_code == 200
    upload_id = up_resp.json()["upload_id"]
    staged_path = _staged_file_path(upload_id, UploadFormat.CSV)
    assert staged_path.exists()

    # Employee 2 CANNOT process Employee 1's upload
    assert (
        client.post("/predict/batch", headers=emp2_h, json={"upload_id": upload_id}).status_code
        == 403
    )
    # Unknown upload -> 404
    assert (
        client.post("/predict/batch", headers=emp1_h, json={"upload_id": 99999}).status_code
        == 404
    )

    # Employee 1 runs batch prediction
    batch_resp = client.post(
        "/predict/batch",
        headers=emp1_h,
        json={"upload_id": upload_id, "include_explanation": True, "top_k": 3},
    )
    assert batch_resp.status_code == 200, batch_resp.text
    b = batch_resp.json()
    assert b["upload_status"] == "PARTIAL_SUCCESS"
    assert b["total_records"] == 4
    assert b["valid_records"] == 2
    assert b["invalid_records"] == 2
    assert b["duplicate_count"] == 1
    assert b["successful_records"] == 2
    assert b["failed_records"] == 2
    assert b["total_records"] == b["valid_records"] + b["invalid_records"]
    assert b["total_records"] == b["successful_records"] + b["failed_records"]
    assert len(b["predictions"]) == 2
    # Staged temporary file MUST be deleted
    assert not staged_path.exists()

    # Re-running already-finalized batch -> 400
    assert (
        client.post("/predict/batch", headers=emp1_h, json={"upload_id": upload_id}).status_code
        == 400
    )

    # Verify DB upload_history & prediction_history FK counts
    conn = get_connection(db_path)
    try:
        uh = conn.execute("SELECT * FROM upload_history WHERE upload_id = ?", (upload_id,)).fetchone()
        assert uh["upload_status"] == "PARTIAL_SUCCESS"
        assert uh["successful_records"] == 2
        assert uh["failed_records"] == 2
        ph_count = conn.execute(
            "SELECT COUNT(*) FROM prediction_history WHERE batch_id = ?", (upload_id,)
        ).fetchone()[0]
        assert ph_count == 2
    finally:
        conn.close()

    # Manager CAN process another employee's valid XLSX upload
    xlsx_up = client.post(
        "/customers/upload",
        headers=emp2_h,
        files={
            "file": (
                "emp2_batch.xlsx",
                _to_xlsx_bytes([dict(SAMPLE_CUSTOMER, customer_reference="X-001")]),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert xlsx_up.status_code == 200
    x_id = xlsx_up.json()["upload_id"]
    x_staged = _staged_file_path(x_id, UploadFormat.XLSX)
    x_batch = client.post("/predict/batch", headers=mgr_h, json={"upload_id": x_id})
    assert x_batch.status_code == 200
    assert x_batch.json()["upload_status"] == "COMPLETED"
    assert not x_staged.exists()

    # History permission checks: emp1 sees 2, mgr sees 3, emp1 cannot query emp2
    emp1_hist = client.get("/predictions/history", headers=emp1_h)
    assert emp1_hist.status_code == 200
    assert emp1_hist.json()["total"] == 2
    assert (
        client.get(f"/predictions/history?user_id={api_env['emp2_id']}", headers=emp1_h).status_code
        == 403
    )
    # Manager sees all 3 (2 from emp1 batch + 1 from xlsx batch executed by mgr)
    mgr_hist = client.get("/predictions/history", headers=mgr_h)
    assert mgr_hist.status_code == 200
    assert mgr_hist.json()["total"] == 3

    # Populated Dashboard Summary contains KPIs + embedded FR-010 analytics
    dash = client.get("/dashboard/summary", headers=mgr_h)
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_customers"] == 3
    assert d["total_predictions"] == 3
    assert d["churn_count"] + d["no_churn_count"] == 3
    assert sum(d["risk_distribution"].values()) == 3
    assert len(d["analytics"]["contract_analysis"]) >= 1
    assert len(d["analytics"]["tenure_analysis"]) >= 1
    assert len(d["analytics"]["internet_service_analysis"]) >= 1
    assert len(d["analytics"]["payment_method_analysis"]) >= 1
    assert len(d["analytics"]["important_churn_factors"]) >= 1
    assert d["analytics"]["explainability_disclaimer"] == NON_CAUSAL_DISCLAIMER
    assert d["upload_summary"]["partial_success_uploads"] == 1
    assert d["upload_summary"]["completed_uploads"] == 1


def test_batch_storage_failure_counted_as_failed_and_cleans_temp_file(
    api_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = api_env["client"]
    emp1_h = api_env["emp1_headers"]
    db_path = api_env["db_path"]

    rows = [
        dict(SAMPLE_CUSTOMER, customer_reference="SF-1"),
        dict(SAMPLE_CUSTOMER, customer_reference="SF-2"),
    ]
    up = client.post(
        "/customers/upload",
        headers=emp1_h,
        files={"file": ("storage_fail.csv", _to_csv_bytes(rows), "text/csv")},
    )
    assert up.status_code == 200
    upload_id = up.json()["upload_id"]
    staged = _staged_file_path(upload_id, UploadFormat.CSV)
    assert staged.exists()

    orig_insert = prediction_service._insert_customer_and_prediction

    def _fail_on_second(*args, **kwargs):
        if kwargs.get("customer_reference") == "SF-2":
            raise sqlite3.OperationalError("simulated write error")
        return orig_insert(*args, **kwargs)

    monkeypatch.setattr(prediction_service, "_insert_customer_and_prediction", _fail_on_second)

    resp = client.post("/predict/batch", headers=emp1_h, json={"upload_id": upload_id})
    assert resp.status_code == 200
    b = resp.json()
    assert b["total_records"] == 2
    assert b["valid_records"] == 2
    assert b["invalid_records"] == 0
    assert b["successful_records"] == 1
    assert b["failed_records"] == 1
    assert b["upload_status"] == "PARTIAL_SUCCESS"
    assert len(b["processing_errors"]) == 1
    assert not staged.exists()

    conn = get_connection(db_path)
    try:
        uh = conn.execute("SELECT * FROM upload_history WHERE upload_id = ?", (upload_id,)).fetchone()
        assert uh["successful_records"] == 1
        assert uh["failed_records"] == 1
    finally:
        conn.close()


def test_batch_unexpected_error_still_deletes_staged_file(
    api_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = api_env["client"]
    emp1_h = api_env["emp1_headers"]

    up = client.post(
        "/customers/upload",
        headers=emp1_h,
        files={"file": ("boom.csv", _to_csv_bytes([SAMPLE_CUSTOMER]), "text/csv")},
    )
    upload_id = up.json()["upload_id"]
    staged = _staged_file_path(upload_id, UploadFormat.CSV)
    assert staged.exists()

    def _boom(*args, **kwargs):
        raise RuntimeError("unexpected boom")

    monkeypatch.setattr(prediction_service, "load_model_bundle", _boom)

    with pytest.raises(RuntimeError, match="unexpected boom"):
        conn = get_connection(api_env["db_path"])
        try:
            emp = conn.execute("SELECT * FROM users WHERE user_id = ?", (api_env["emp1_id"],)).fetchone()
            from database.models import UserRecord
            prediction_service.run_batch_prediction(
                conn,
                user=UserRecord.from_row(emp),
                upload_id=upload_id,
            )
        finally:
            conn.close()

    assert not staged.exists()


def test_main_app_registers_expected_tdd_routes_without_conflicts(api_env) -> None:
    client = api_env["client"]
    mgr_h = api_env["mgr_headers"]
    schema_paths = client.app.openapi()["paths"]
    routes = {
        (path, method.upper())
        for path, ops in schema_paths.items()
        for method in ops.keys()
    }
    expected = {
        ("/auth/login", "POST"),
        ("/auth/logout", "POST"),
        ("/customers/upload", "POST"),
        ("/predict/single", "POST"),
        ("/predict/batch", "POST"),
        ("/predictions/history", "GET"),
        ("/dashboard/summary", "GET"),
        ("/model/metrics", "GET"),
        ("/users", "GET"),
        ("/users", "POST"),
        ("/users/{user_id}", "PATCH"),
        ("/users/{user_id}/deactivate", "PATCH"),
        ("/users/audit-logs", "GET"),
        ("/ai/status", "GET"),
        ("/ai/explain", "POST"),
        ("/ai/batch-summary", "POST"),
        ("/ai/manager-summary", "POST"),
    }
    assert routes == expected
    # Confirm /users/audit-logs does not collide with /users/{user_id}
    assert client.get("/users/audit-logs", headers=mgr_h).status_code == 200
