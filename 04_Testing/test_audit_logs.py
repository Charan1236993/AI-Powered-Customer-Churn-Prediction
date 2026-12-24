"""User administration audit logging tests and Manager-only access checks.

Covers TC-027..TC-029, TDD-TC-013, secret exclusion, filtering/pagination,
and transactional rollback between user mutations and audit log inserts.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.bootstrap_manager import bootstrap_initial_manager
from backend.routes import audit_logs, auth, users
from backend.services import user_service
from backend.services.audit_service import record_audit_log
from database.db_connection import get_connection, get_db, init_db
from database.models import AuditAction, UserRole

TEST_SECRET = "audit-api-test-secret-key-at-least-32-chars!"
MANAGER_PW = "ManagerStrong!2026"
EMP_PW = "EmployeeStrong!2026"
RESET_PW = "EmployeeReset!2027"


def _build_app(db_path: Path) -> FastAPI:
    app = FastAPI()

    def _override_db():
        conn = get_connection(db_path)
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[get_db] = _override_db
    app.include_router(auth.router)
    app.include_router(audit_logs.router)
    app.include_router(users.router)
    return app


def _login_headers(client: TestClient, email: str, password: str) -> tuple[dict[str, str], str]:
    resp = client.post("/auth/login", json={"identifier": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, token


@pytest.fixture
def env_and_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "audit_test.db"
    init_db(db_path)
    monkeypatch.setenv("CHURN_DB_PATH", str(db_path))
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")

    manager = bootstrap_initial_manager(
        full_name="Audit Manager",
        email="audit.manager@example.com",
        password=MANAGER_PW,
        db_path=db_path,
    )
    client = TestClient(_build_app(db_path))
    return db_path, client, manager


def test_audit_logs_record_all_actions_without_secrets(env_and_client) -> None:
    db_path, client, manager = env_and_client
    mgr_headers, mgr_token = _login_headers(client, "audit.manager@example.com", MANAGER_PW)

    # Create employee
    emp_resp = client.post(
        "/users",
        headers=mgr_headers,
        json={
            "full_name": "Bob Employee",
            "email": "bob@example.com",
            "password": EMP_PW,
            "role": "RETENTION_EMPLOYEE",
        },
    )
    assert emp_resp.status_code == 201
    bob_id = emp_resp.json()["user_id"]

    # Update profile + change role + reset password
    upd_resp = client.patch(
        f"/users/{bob_id}",
        headers=mgr_headers,
        json={"full_name": "Bob Senior", "role": "MANAGER", "password": RESET_PW},
    )
    assert upd_resp.status_code == 200

    # Deactivate Bob
    deact_resp = client.patch(f"/users/{bob_id}/deactivate", headers=mgr_headers)
    assert deact_resp.status_code == 200

    # Fetch audit logs as Manager
    logs_resp = client.get("/users/audit-logs", headers=mgr_headers)
    assert logs_resp.status_code == 200, logs_resp.text
    payload = logs_resp.json()
    # 1 bootstrap + 1 create + 1 update + 1 role change + 1 password reset + 1 deactivate = 6
    assert payload["total"] == 6
    actions = {item["action"] for item in payload["audit_logs"]}
    assert actions == {
        AuditAction.CREATE_USER.value,
        AuditAction.UPDATE_USER.value,
        AuditAction.ROLE_CHANGE.value,
        AuditAction.PASSWORD_RESET.value,
        AuditAction.DEACTIVATE_USER.value,
    }

    # Verify actor/target IDs and NO secrets anywhere in raw serialized JSON
    raw_text = json.dumps(payload)
    for forbidden in (MANAGER_PW, EMP_PW, RESET_PW, "$argon2", mgr_token):
        assert forbidden not in raw_text

    # Filter by target_user_id and action
    filtered = client.get(
        f"/users/audit-logs?target_user_id={bob_id}&action=PASSWORD_RESET",
        headers=mgr_headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    entry = filtered.json()["audit_logs"][0]
    assert entry["actor_user_id"] == manager.user_id
    assert entry["target_user_id"] == bob_id

    # Pagination works
    paged = client.get("/users/audit-logs?limit=2&offset=1", headers=mgr_headers)
    assert paged.status_code == 200
    assert len(paged.json()["audit_logs"]) == 2
    assert paged.json()["total"] == 6

    # Check DB directly too
    conn = get_connection(db_path)
    try:
        db_dump = json.dumps([dict(r) for r in conn.execute("SELECT * FROM user_audit_logs").fetchall()])
        for forbidden in (MANAGER_PW, EMP_PW, RESET_PW, "$argon2", mgr_token):
            assert forbidden not in db_dump
    finally:
        conn.close()


def test_audit_logs_access_restricted_to_managers(env_and_client) -> None:
    _, client, _ = env_and_client
    mgr_headers, _ = _login_headers(client, "audit.manager@example.com", MANAGER_PW)

    emp_resp = client.post(
        "/users",
        headers=mgr_headers,
        json={
            "full_name": "Viewer Emp",
            "email": "viewer@example.com",
            "password": EMP_PW,
            "role": "RETENTION_EMPLOYEE",
        },
    )
    assert emp_resp.status_code == 201
    emp_headers, _ = _login_headers(client, "viewer@example.com", EMP_PW)

    assert client.get("/users/audit-logs").status_code == 401
    assert client.get("/users/audit-logs", headers=emp_headers).status_code == 403
    assert client.get("/users/audit-logs", headers=mgr_headers).status_code == 200


def test_record_audit_log_rejects_sensitive_keys(env_and_client) -> None:
    db_path, _, manager = env_and_client
    conn = get_connection(db_path)
    try:
        for bad_details in (
            {"password": "secret"},
            {"nested": {"password_hash": "$argon2id$..."}},
            {"access_token": "eyJ..."},
        ):
            with pytest.raises(ValueError):
                record_audit_log(
                    conn,
                    actor_user_id=manager.user_id,
                    target_user_id=manager.user_id,
                    action=AuditAction.UPDATE_USER,
                    details=bad_details,
                )
    finally:
        conn.close()


def test_create_user_rolls_back_if_audit_insert_fails(
    env_and_client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path, _, manager = env_and_client

    def _fail_audit(*args, **kwargs):
        raise RuntimeError("audit write failed")

    monkeypatch.setattr(user_service, "record_audit_log", _fail_audit)

    conn = get_connection(db_path)
    try:
        with pytest.raises(RuntimeError, match="audit write failed"):
            user_service.create_user(
                conn,
                actor=manager,
                full_name="Ghost User",
                email="ghost@example.com",
                password=EMP_PW,
                role=UserRole.RETENTION_EMPLOYEE,
            )

        # User row must NOT exist because the transaction rolled back
        row = conn.execute(
            "SELECT 1 FROM users WHERE email = 'ghost@example.com'"
        ).fetchone()
        assert row is None
    finally:
        conn.close()
