"""Authentication API, User Administration API, and Manager safety tests.

Covers TC-001, TC-002, TC-015..TC-024, TC-032..TC-034, TC-039 and
TDD-TC-009..TDD-TC-012, TDD-TC-015, TDD-TC-021.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.authentication import TokenRevocationError, verify_password
from backend.bootstrap_manager import bootstrap_initial_manager
from backend.routes import audit_logs, auth, users
from database.db_connection import get_connection, get_db, init_db

TEST_SECRET = "users-api-test-secret-key-at-least-32-chars!"
MANAGER_PW = "ManagerStrong!2026"
EMP_PW = "EmployeeStrong!2026"


def _build_app(db_path: Path) -> FastAPI:
    app = FastAPI()

    def _override_db():
        conn = get_connection(db_path)
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[get_db] = _override_db
    # Register audit_logs before users so /users/audit-logs resolves unambiguously.
    app.include_router(auth.router)
    app.include_router(audit_logs.router)
    app.include_router(users.router)
    return app


def _login_headers(client: TestClient, identifier: str, password: str) -> tuple[dict[str, str], dict]:
    resp = client.post("/auth/login", json={"identifier": identifier, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body


@pytest.fixture
def env_and_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "users_test.db"
    init_db(db_path)
    monkeypatch.setenv("CHURN_DB_PATH", str(db_path))
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")
    monkeypatch.delenv("JWT_ISSUER", raising=False)
    monkeypatch.delenv("JWT_AUDIENCE", raising=False)

    manager = bootstrap_initial_manager(
        full_name="Root Manager",
        email="root.manager@example.com",
        username="rootmgr",
        password=MANAGER_PW,
        db_path=db_path,
    )
    client = TestClient(_build_app(db_path))
    return db_path, client, manager


def test_login_email_username_and_logout_revocation(env_and_client) -> None:
    db_path, client, _ = env_and_client

    # Missing identifier -> 400
    assert client.post("/auth/login", json={"password": MANAGER_PW}).status_code == 400
    # Wrong password -> 401
    assert (
        client.post(
            "/auth/login",
            json={"identifier": "root.manager@example.com", "password": "Wrong!Password1"},
        ).status_code
        == 401
    )
    # Login by email (case-insensitive)
    mgr_headers, body = _login_headers(client, "ROOT.MANAGER@example.com", MANAGER_PW)
    assert body["token_type"] == "bearer"
    assert "password_hash" not in body["user"]
    assert "password" not in body["user"]

    # Login by username
    mgr_headers_2, _ = _login_headers(client, "rootmgr", MANAGER_PW)
    assert client.get("/users", headers=mgr_headers_2).status_code == 200

    # Logout revokes current token only
    raw_token = mgr_headers["Authorization"].split(" ", 1)[1]
    logout_resp = client.post("/auth/logout", headers=mgr_headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["revoked"] is True

    # Revoked token rejected on subsequent requests
    assert client.get("/users", headers=mgr_headers).status_code == 401
    assert client.post("/auth/logout", headers=mgr_headers).status_code == 401

    # Raw JWT is never stored in revoked_tokens
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT token_id FROM revoked_tokens").fetchall()
        assert len(rows) == 1
        assert rows[0]["token_id"] != raw_token
    finally:
        conn.close()


def test_logout_failure_does_not_report_success(env_and_client, monkeypatch: pytest.MonkeyPatch) -> None:
    _, client, _ = env_and_client
    mgr_headers, _ = _login_headers(client, "root.manager@example.com", MANAGER_PW)

    def _boom(*args, **kwargs):
        raise TokenRevocationError("simulated DB failure")

    monkeypatch.setattr(auth, "revoke_token", _boom)
    resp = client.post("/auth/logout", headers=mgr_headers)
    assert resp.status_code == 500
    body = resp.json()
    assert body.get("revoked") is not True
    assert "could not be confirmed" in body["detail"].lower()


def test_manager_create_list_update_role_change_and_deactivate(env_and_client) -> None:
    db_path, client, manager = env_and_client
    mgr_headers, _ = _login_headers(client, "root.manager@example.com", MANAGER_PW)

    # Create Retention Employee
    create_resp = client.post(
        "/users",
        headers=mgr_headers,
        json={
            "full_name": "Alice Employee",
            "email": "alice@example.com",
            "username": "alice_emp",
            "password": EMP_PW,
            "role": "RETENTION_EMPLOYEE",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    alice = create_resp.json()
    assert alice["role"] == "RETENTION_EMPLOYEE"
    assert alice["role_display"] == "Customer Retention Employee"
    assert alice["account_status"] == "Active"
    assert "password_hash" not in alice
    assert "password" not in alice

    # Verify stored password hash is Argon2
    conn = get_connection(db_path)
    try:
        stored_hash = conn.execute(
            "SELECT password_hash FROM users WHERE user_id = ?", (alice["user_id"],)
        ).fetchone()["password_hash"]
        assert stored_hash.startswith("$argon2")
        assert verify_password(EMP_PW, stored_hash) is True
    finally:
        conn.close()

    # Duplicate email / username rejected (case-insensitive)
    dup_email = client.post(
        "/users",
        headers=mgr_headers,
        json={
            "full_name": "Dup Email",
            "email": "ALICE@example.com",
            "password": EMP_PW,
            "role": "RETENTION_EMPLOYEE",
        },
    )
    assert dup_email.status_code == 400

    dup_username = client.post(
        "/users",
        headers=mgr_headers,
        json={
            "full_name": "Dup Username",
            "email": "unique@example.com",
            "username": "ALICE_EMP",
            "password": EMP_PW,
            "role": "RETENTION_EMPLOYEE",
        },
    )
    assert dup_username.status_code == 400

    # List users never exposes password_hash
    list_resp = client.get("/users", headers=mgr_headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 2
    for u in list_resp.json()["users"]:
        assert "password_hash" not in u

    # Employee cannot access any User Administration endpoint
    alice_headers, _ = _login_headers(client, "alice@example.com", EMP_PW)
    assert client.get("/users", headers=alice_headers).status_code == 403
    assert (
        client.post(
            "/users",
            headers=alice_headers,
            json={
                "full_name": "Unauth",
                "email": "unauth@example.com",
                "password": EMP_PW,
                "role": "RETENTION_EMPLOYEE",
            },
        ).status_code
        == 403
    )
    assert (
        client.patch(f"/users/{manager.user_id}", headers=alice_headers, json={"full_name": "Hack"}).status_code
        == 403
    )
    assert (
        client.patch(f"/users/{manager.user_id}/deactivate", headers=alice_headers).status_code
        == 403
    )

    # Unauthenticated requests -> 401
    assert client.get("/users").status_code == 401

    # Update profile + promote role to MANAGER (takes effect on next request with EXISTING token!)
    update_resp = client.patch(
        f"/users/{alice['user_id']}",
        headers=mgr_headers,
        json={"full_name": "Alice Manager", "username": None, "role": "MANAGER"},
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["full_name"] == "Alice Manager"
    assert update_resp.json()["username"] is None
    assert update_resp.json()["role"] == "MANAGER"

    # Alice's PREVIOUS token now grants Manager access immediately
    assert client.get("/users", headers=alice_headers).status_code == 200

    # Password reset by Manager
    new_pw = "AliceResetPass!2027"
    reset_resp = client.patch(
        f"/users/{alice['user_id']}",
        headers=mgr_headers,
        json={"password": new_pw},
    )
    assert reset_resp.status_code == 200
    assert (
        client.post("/auth/login", json={"identifier": "alice@example.com", "password": EMP_PW}).status_code
        == 401
    )
    alice_new_headers, _ = _login_headers(client, "alice@example.com", new_pw)

    # Deactivate Alice -> existing token rejected immediately & future login rejected (403)
    deact_resp = client.patch(f"/users/{alice['user_id']}/deactivate", headers=mgr_headers)
    assert deact_resp.status_code == 200
    assert deact_resp.json()["is_active"] is False
    assert client.get("/users", headers=alice_new_headers).status_code == 401
    assert (
        client.post("/auth/login", json={"identifier": "alice@example.com", "password": new_pw}).status_code
        == 403
    )

    # Deactivating already-deactivated user -> 400
    assert client.patch(f"/users/{alice['user_id']}/deactivate", headers=mgr_headers).status_code == 400

    # Unknown user_id -> 404
    assert client.patch("/users/99999", headers=mgr_headers, json={"full_name": "X"}).status_code == 404
    assert client.patch("/users/99999/deactivate", headers=mgr_headers).status_code == 404


def test_manager_safety_rules_prevent_lockout(env_and_client) -> None:
    _, client, root_manager = env_and_client
    mgr_headers, _ = _login_headers(client, "root.manager@example.com", MANAGER_PW)

    # Cannot self-deactivate
    self_deact = client.patch(
        f"/users/{root_manager.user_id}/deactivate",
        headers=mgr_headers,
    )
    assert self_deact.status_code == 400

    # Cannot demote the last active Manager
    demote_last = client.patch(
        f"/users/{root_manager.user_id}",
        headers=mgr_headers,
        json={"role": "RETENTION_EMPLOYEE"},
    )
    assert demote_last.status_code == 400

    # Create a second Manager -> now demoting root_manager is allowed
    second_resp = client.post(
        "/users",
        headers=mgr_headers,
        json={
            "full_name": "Second Manager",
            "email": "second@example.com",
            "password": MANAGER_PW,
            "role": "MANAGER",
        },
    )
    assert second_resp.status_code == 201
    second_mgr_headers, _ = _login_headers(client, "second@example.com", MANAGER_PW)

    demote_ok = client.patch(
        f"/users/{root_manager.user_id}",
        headers=second_mgr_headers,
        json={"role": "RETENTION_EMPLOYEE"},
    )
    assert demote_ok.status_code == 200
    assert demote_ok.json()["role"] == "RETENTION_EMPLOYEE"
    assert client.get("/users", headers=mgr_headers).status_code == 403

    # Second Manager is now the last active Manager and still cannot self-deactivate or demote
    second_id = second_resp.json()["user_id"]
    assert client.patch(f"/users/{second_id}/deactivate", headers=second_mgr_headers).status_code == 400
    assert (
        client.patch(
            f"/users/{second_id}",
            headers=second_mgr_headers,
            json={"role": "RETENTION_EMPLOYEE"},
        ).status_code
        == 400
    )
