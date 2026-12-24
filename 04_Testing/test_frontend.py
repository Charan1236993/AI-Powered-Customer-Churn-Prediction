"""Frontend session, API client, role navigation, and Streamlit smoke tests."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest
import requests
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.bootstrap_manager import bootstrap_initial_manager
from backend.main import create_app
from backend.services.user_service import create_user
from database.db_connection import get_connection, init_db
from database.models import UserRole
from frontend.api_client import ApiClientError, ChurnApiClient
from frontend.session import (
    EMPLOYEE_NAV_ITEMS,
    MANAGER_NAV_ITEMS,
    ROLE_MANAGER,
    ROLE_RETENTION_EMPLOYEE,
    expire_session_with_notice,
    get_nav_items,
    is_authenticated,
    perform_logout,
    set_authenticated_session,
)
from ml.train_model import save_metrics_to_db

TEST_SECRET = "frontend-test-secret-key-at-least-32-chars!"
MANAGER_PW = "ManagerStrong!2026"
EMP_PW = "EmployeeStrong!2026"

SAMPLE_CUSTOMER = {
    "customer_reference": "FE-0001",
    "gender": "Female",
    "senior_citizen": 0,
    "partner": "No",
    "dependents": "No",
    "tenure": 4,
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
    "monthly_charges": 84.0,
    "total_charges": 336.0,
}


class _TestClientRequestsAdapter:
    """Adapter routing ChurnApiClient HTTP calls into FastAPI TestClient."""

    def __init__(self, test_client: TestClient) -> None:
        self._tc = test_client

    def request(self, method: str, url: str, **kwargs):
        path = url.replace("http://testserver", "")
        kwargs.pop("timeout", None)
        return self._tc.request(method, path, **kwargs)


@pytest.fixture
def frontend_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "fe_test.db"
    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()

    monkeypatch.setenv("CHURN_DB_PATH", str(db_path))
    monkeypatch.setenv("CHURN_UPLOAD_STAGING_DIR", str(staging_dir))
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")

    init_db(db_path)
    manager = bootstrap_initial_manager(
        full_name="FE Manager",
        email="fe.mgr@example.com",
        password=MANAGER_PW,
        db_path=db_path,
    )
    conn = get_connection(db_path)
    try:
        create_user(
            conn,
            actor=manager,
            full_name="FE Employee",
            email="fe.emp@example.com",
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

    tc = TestClient(create_app())
    client = ChurnApiClient(
        base_url="http://testserver",
        session=_TestClientRequestsAdapter(tc),  # type: ignore[arg-type]
    )
    return client


def test_role_navigation_separates_manager_and_employee() -> None:
    mgr_nav = get_nav_items(ROLE_MANAGER)
    emp_nav = get_nav_items(ROLE_RETENTION_EMPLOYEE)
    assert mgr_nav == MANAGER_NAV_ITEMS
    assert emp_nav == EMPLOYEE_NAV_ITEMS

    for manager_only in ("Dashboard", "Analytics", "Model Performance", "User Administration", "Audit Records"):
        assert manager_only in mgr_nav
        assert manager_only not in emp_nav
    assert "Own Prediction History" in emp_nav


def test_session_strips_sensitive_keys_and_handles_logout_outcomes() -> None:
    state: dict = {}
    set_authenticated_session(
        state,
        {
            "access_token": "tok-abc",
            "user": {
                "user_id": 1,
                "role": ROLE_MANAGER,
                "password": "should-be-stripped",
                "password_hash": "should-be-stripped",
            },
        },
    )
    assert is_authenticated(state) is True
    assert "password" not in state["user"]
    assert "password_hash" not in state["user"]

    # Logout success
    ok_client = MagicMock(spec=ChurnApiClient)
    ok_client.logout.return_value = {"revoked": True}
    revoked_ok, msg_ok = perform_logout(state, ok_client)
    assert revoked_ok is True
    assert is_authenticated(state) is False
    assert state["logout_notice"]["level"] == "success"
    assert "logged out securely" in msg_ok.lower()

    # Logout failure (revocation NOT confirmed) -> MUST still clear local state
    set_authenticated_session(
        state,
        {"access_token": "tok-def", "user": {"user_id": 1, "role": ROLE_MANAGER}},
    )
    fail_client = MagicMock(spec=ChurnApiClient)
    fail_client.logout.side_effect = ApiClientError(
        "Token revocation failed. Server-side logout could not be confirmed.",
        status_code=500,
    )
    revoked_fail, msg_fail = perform_logout(state, fail_client)
    assert revoked_fail is False
    assert is_authenticated(state) is False
    assert state["logout_notice"]["level"] == "warning"
    assert "failed" in msg_fail.lower()
    assert "tok-def" not in msg_fail

    # Expire session helper
    set_authenticated_session(
        state,
        {"access_token": "tok-ghi", "user": {"user_id": 1, "role": ROLE_MANAGER}},
    )
    expire_session_with_notice(state)
    assert is_authenticated(state) is False
    assert state["logout_notice"]["level"] == "warning"


def test_api_client_connection_failure_is_sanitized() -> None:
    broken_session = MagicMock()
    broken_session.request.side_effect = requests.exceptions.ConnectionError("secret internal socket")
    client = ChurnApiClient(base_url="http://127.0.0.1:9999", session=broken_session)

    with pytest.raises(ApiClientError) as exc_info:
        client.login("a@example.com", "pw")
    assert exc_info.value.is_connection_error is True
    assert "secret internal socket" not in exc_info.value.message


def test_api_client_full_manager_and_employee_workflows(frontend_env: ChurnApiClient) -> None:
    client = frontend_env

    # Manager login & management endpoints
    mgr_login = client.login("fe.mgr@example.com", MANAGER_PW)
    mgr_token = mgr_login["access_token"]
    assert "password_hash" not in mgr_login["user"]

    users_res = client.list_users(mgr_token)
    assert users_res["total"] == 2
    audits_res = client.get_audit_logs(mgr_token)
    assert audits_res["total"] >= 2
    metrics_res = client.get_model_metrics(mgr_token)
    assert metrics_res["selected_model"] == "LogisticRegression"

    # Employee login & authorized workflows
    emp_login = client.login("fe.emp@example.com", EMP_PW)
    emp_token = emp_login["access_token"]

    # Backend rejects employee on Manager-only endpoints
    for fn in (
        lambda: client.get_dashboard_summary(emp_token),
        lambda: client.get_model_metrics(emp_token),
        lambda: client.list_users(emp_token),
        lambda: client.get_audit_logs(emp_token),
    ):
        with pytest.raises(ApiClientError) as exc_info:
            fn()
        assert exc_info.value.status_code == 403

    # Single prediction
    single = client.predict_single(emp_token, SAMPLE_CUSTOMER, include_explanation=True, top_k=3)
    assert single["predicted_label"] in {"Churn", "No Churn"}
    assert len(single["explanation"]["factors"]) == 3

    # Upload + Batch prediction
    csv_bytes = pd.DataFrame([dict(SAMPLE_CUSTOMER, customer_reference="FE-B1")]).to_csv(index=False).encode("utf-8")
    up = client.upload_customers(emp_token, "fe.csv", csv_bytes, "text/csv")
    assert up["upload_status"] == "VALIDATED"
    batch = client.predict_batch(emp_token, up["upload_id"], include_explanation=True, top_k=3)
    assert batch["upload_status"] == "COMPLETED"
    assert batch["successful_records"] == 1

    # Employee history & Manager dashboard populated
    emp_hist = client.get_prediction_history(emp_token)
    assert emp_hist["total"] == 2
    dash = client.get_dashboard_summary(mgr_token)
    assert dash["total_predictions"] == 2

    # Logout revokes token on backend
    state: dict = {}
    set_authenticated_session(state, emp_login)
    revoked_ok, _ = perform_logout(state, client)
    assert revoked_ok is True
    with pytest.raises(ApiClientError) as exc_info:
        client.get_prediction_history(emp_token)
    assert exc_info.value.status_code == 401


def test_streamlit_login_screen_renders_without_exception() -> None:
    from streamlit.testing.v1 import AppTest

    app_path = SOURCE_ROOT / "frontend" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=15)
    at.run()
    assert len(at.exception) == 0
    assert any("Customer Churn Prediction" in m.value for m in at.markdown)
    assert len(at.text_input) == 2
