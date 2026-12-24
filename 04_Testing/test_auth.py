"""Authentication, JWT HS256, revocation, RBAC dependency, and bootstrap tests.

Covers TDD-TC-001 through TDD-TC-014 and TDD-TC-019 through TDD-TC-024 for
the database and security foundation layer.
"""

from __future__ import annotations

import concurrent.futures
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.authentication import (
    ExpiredTokenError,
    InactiveAccountError,
    InvalidCredentialsError,
    InvalidTokenError,
    authenticate_user,
    cleanup_expired_revoked_tokens,
    create_access_token,
    decode_access_token,
    hash_password,
    is_token_revoked,
    revoke_token,
    validate_password_policy,
    verify_password,
)
from backend.bootstrap_manager import (
    BootstrapDisabledError,
    BootstrapValidationError,
    bootstrap_initial_manager,
)
from backend.dependencies import (
    get_current_user,
    require_manager,
    require_record_owner_or_manager,
)
from database.db_connection import get_connection, get_db, init_db, utc_now_iso
from database.models import UserRecord, UserRole

TEST_SECRET = "unit-test-secret-key-at-least-32-chars-long!"


@pytest.fixture
def configured_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_path = tmp_path / "auth_test.db"
    init_db(db_path)
    monkeypatch.setenv("CHURN_DB_PATH", str(db_path))
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")
    monkeypatch.delenv("JWT_ISSUER", raising=False)
    monkeypatch.delenv("JWT_AUDIENCE", raising=False)
    return db_path


def _insert_user(
    db_path: Path,
    *,
    full_name: str,
    email: str,
    password: str,
    role: UserRole,
    username: str | None = None,
    is_active: bool = True,
) -> int:
    conn = get_connection(db_path)
    now = utc_now_iso()
    try:
        cur = conn.execute(
            """
            INSERT INTO users (
                full_name, username, email, password_hash, role,
                is_active, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                full_name,
                username,
                email,
                hash_password(password),
                role.value,
                1 if is_active else 0,
                now,
                now,
            ),
        )
        return int(cur.lastrowid)
    finally:
        conn.close()


def _build_test_app(db_path: Path) -> FastAPI:
    app = FastAPI()

    def _override_db():
        conn = get_connection(db_path)
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[get_db] = _override_db

    @app.get("/protected")
    def protected_route(user: UserRecord = Depends(get_current_user)):
        return {"user_id": user.user_id, "role": user.role.value}

    @app.get("/manager-only")
    def manager_route(user: UserRecord = Depends(require_manager)):
        return {"user_id": user.user_id, "role": user.role.value}

    @app.get("/records/{owner_id}")
    def owned_record(owner_id: int, user: UserRecord = Depends(get_current_user)):
        require_record_owner_or_manager(user, owner_id)
        return {"owner_id": owner_id}

    return app


def test_argon2_hash_and_verify() -> None:
    pw = "StrongPass!2026"
    pw_hash = hash_password(pw)
    assert pw_hash.startswith("$argon2")
    assert pw not in pw_hash
    assert verify_password(pw, pw_hash) is True
    assert verify_password("WrongPass!2026", pw_hash) is False
    assert verify_password(pw, "not-a-valid-hash") is False


def test_password_policy_validation() -> None:
    validate_password_policy("ValidPass!2026")
    for weak in ("", "Short!1", "alllowercase1!", "ALLUPPERCASE1!", "NoDigitsHere!!", "NoSpecial12345"):
        with pytest.raises(ValueError):
            validate_password_policy(weak)


def test_jwt_requires_strong_env_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        create_access_token(1)

    monkeypatch.setenv("JWT_SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError):
        create_access_token(1)


def test_jwt_hs256_lifecycle_and_invalid_tokens(configured_env: Path) -> None:
    issued = create_access_token(42)
    decoded = decode_access_token(issued["access_token"])
    assert decoded["user_id"] == 42
    assert decoded["jti"] == issued["jti"]

    # Wrong signature
    tampered = jwt.encode(
        {
            "sub": "42",
            "jti": "abc",
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
        },
        "another-secret-key-that-is-also-long-enough!",
        algorithm="HS256",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered)

    # Unexpected algorithm rejected (HS512)
    wrong_alg = jwt.encode(
        {
            "sub": "42",
            "jti": "abc",
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
        },
        TEST_SECRET,
        algorithm="HS512",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(wrong_alg)

    # Missing jti claim rejected
    missing_jti = jwt.encode(
        {
            "sub": "42",
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
        },
        TEST_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(missing_jti)

    # Expired token rejected
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    expired = jwt.encode(
        {
            "sub": "42",
            "jti": "expired-jti",
            "iat": int((past - timedelta(minutes=5)).timestamp()),
            "exp": int(past.timestamp()),
        },
        TEST_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(ExpiredTokenError):
        decode_access_token(expired)


def test_jwt_issuer_and_audience_when_configured(
    configured_env: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JWT_ISSUER", "churn-api")
    monkeypatch.setenv("JWT_AUDIENCE", "churn-ui")
    issued = create_access_token(7)
    assert decode_access_token(issued["access_token"])["user_id"] == 7

    monkeypatch.setenv("JWT_AUDIENCE", "other-app")
    with pytest.raises(InvalidTokenError):
        decode_access_token(issued["access_token"])


def test_authenticate_user_and_revocation_cleanup(configured_env: Path) -> None:
    pw = "SecurePass!2026"
    active_id = _insert_user(
        configured_env,
        full_name="Active Emp",
        email="emp@example.com",
        username="emp_user",
        password=pw,
        role=UserRole.RETENTION_EMPLOYEE,
        is_active=True,
    )
    _insert_user(
        configured_env,
        full_name="Inactive Emp",
        email="inactive@example.com",
        password=pw,
        role=UserRole.RETENTION_EMPLOYEE,
        is_active=False,
    )

    conn = get_connection(configured_env)
    try:
        assert authenticate_user(conn, "EMP@example.com", pw).user_id == active_id
        assert authenticate_user(conn, "emp_user", pw).user_id == active_id

        with pytest.raises(InvalidCredentialsError):
            authenticate_user(conn, "emp@example.com", "WrongPass!2026")
        with pytest.raises(InvalidCredentialsError):
            authenticate_user(conn, "nobody@example.com", pw)
        with pytest.raises(InactiveAccountError):
            authenticate_user(conn, "inactive@example.com", pw)

        # Revocation & cleanup
        old_exp = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        future_exp = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        revoke_token(conn, "old-jti", active_id, old_exp)
        revoke_token(conn, "future-jti", active_id, future_exp)
        # Idempotent repeat revocation for same jti
        revoke_token(conn, "future-jti", active_id, future_exp)

        assert is_token_revoked(conn, "old-jti") is True
        assert is_token_revoked(conn, "future-jti") is True
        assert cleanup_expired_revoked_tokens(conn) == 1
        assert is_token_revoked(conn, "old-jti") is False
        assert is_token_revoked(conn, "future-jti") is True
    finally:
        conn.close()


def test_fastapi_dependencies_rbac_revocation_deactivation_and_role_change(
    configured_env: Path,
) -> None:
    emp_id = _insert_user(
        configured_env,
        full_name="Emp One",
        email="emp1@example.com",
        password="EmpPassword!2026",
        role=UserRole.RETENTION_EMPLOYEE,
    )
    other_emp_id = _insert_user(
        configured_env,
        full_name="Emp Two",
        email="emp2@example.com",
        password="EmpPassword!2026",
        role=UserRole.RETENTION_EMPLOYEE,
    )

    client = TestClient(_build_test_app(configured_env))

    # Missing header -> 401
    assert client.get("/protected").status_code == 401

    issued = create_access_token(emp_id)
    headers = {"Authorization": f"Bearer {issued['access_token']}"}

    # Valid employee -> 200 on protected, 403 on manager-only
    assert client.get("/protected", headers=headers).status_code == 200
    assert client.get("/manager-only", headers=headers).status_code == 403

    # Record ownership enforced
    assert client.get(f"/records/{emp_id}", headers=headers).status_code == 200
    assert client.get(f"/records/{other_emp_id}", headers=headers).status_code == 403

    # Live DB role change takes effect on next request without issuing a new token
    conn = get_connection(configured_env)
    try:
        conn.execute(
            "UPDATE users SET role = ? WHERE user_id = ?",
            (UserRole.MANAGER.value, emp_id),
        )
        assert client.get("/manager-only", headers=headers).status_code == 200
        assert client.get(f"/records/{other_emp_id}", headers=headers).status_code == 200

        # Deactivating user invalidates existing token immediately
        conn.execute("UPDATE users SET is_active = 0 WHERE user_id = ?", (emp_id,))
        assert client.get("/protected", headers=headers).status_code == 401

        # Reactivate, then revoke token -> 401
        conn.execute("UPDATE users SET is_active = 1 WHERE user_id = ?", (emp_id,))
        assert client.get("/protected", headers=headers).status_code == 200
        revoke_token(conn, issued["jti"], emp_id, issued["expires_at"])
        assert client.get("/protected", headers=headers).status_code == 401
    finally:
        conn.close()


def test_bootstrap_initial_manager_one_time_and_stays_disabled(configured_env: Path) -> None:
    pw = "ManagerStrong!2026"

    # Invalid input rejected
    with pytest.raises(BootstrapValidationError):
        bootstrap_initial_manager(
            full_name="Bad Email",
            email="not-an-email",
            password=pw,
            db_path=configured_env,
        )

    # First bootstrap succeeds
    manager = bootstrap_initial_manager(
        full_name="First Manager",
        email="first.manager@example.com",
        username="firstmgr",
        password=pw,
        db_path=configured_env,
    )
    assert manager.role == UserRole.MANAGER
    assert manager.is_active is True
    assert verify_password(pw, manager.password_hash) is True

    # Audit log created without secrets
    conn = get_connection(configured_env)
    try:
        audit = conn.execute("SELECT * FROM user_audit_logs").fetchone()
        assert audit is not None
        assert pw not in audit["details"]
        assert manager.password_hash not in audit["details"]
        parsed = json.loads(audit["details"])
        assert parsed["source"] == "initial_cli_bootstrap"

        # Second attempt rejected while active
        with pytest.raises(BootstrapDisabledError):
            bootstrap_initial_manager(
                full_name="Second Manager",
                email="second.manager@example.com",
                password=pw,
                db_path=configured_env,
            )

        # Deactivate initial Manager -> bootstrap STILL permanently disabled
        conn.execute("UPDATE users SET is_active = 0 WHERE user_id = ?", (manager.user_id,))
        with pytest.raises(BootstrapDisabledError):
            bootstrap_initial_manager(
                full_name="Third Manager",
                email="third.manager@example.com",
                password=pw,
                db_path=configured_env,
            )
    finally:
        conn.close()


def test_bootstrap_concurrent_attempts_create_only_one_manager(tmp_path: Path) -> None:
    db_path = tmp_path / "concurrent_bootstrap.db"
    init_db(db_path)

    def _attempt(idx: int) -> str:
        try:
            bootstrap_initial_manager(
                full_name=f"Manager {idx}",
                email=f"mgr{idx}@example.com",
                password="ConcurrentPass!2026",
                db_path=db_path,
            )
            return "created"
        except BootstrapDisabledError:
            return "disabled"

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        results = list(executor.map(_attempt, range(6)))

    assert results.count("created") == 1
    assert results.count("disabled") == 5

    conn = get_connection(db_path)
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'MANAGER'"
        ).fetchone()[0]
        assert count == 1
    finally:
        conn.close()
