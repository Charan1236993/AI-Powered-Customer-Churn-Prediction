"""Database schema, constraint, relationship, and transaction tests."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from database.db_connection import get_connection, init_db, transaction, utc_now_iso
from database.models import (
    UserRecord,
    UserRole,
    get_role_display_name,
    map_prediction_label,
)


def _create_user(
    conn: sqlite3.Connection,
    *,
    full_name: str = "Test Manager",
    email: str = "manager@example.com",
    username: str | None = "manager1",
    role: str = "MANAGER",
    is_active: int = 1,
) -> int:
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO users (
            full_name, username, email, password_hash, role,
            is_active, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (full_name, username, email, "$argon2id$dummyhashvalue", role, is_active, now, now),
    )
    return int(cur.lastrowid)


def _create_customer(
    conn: sqlite3.Connection,
    user_id: int,
    customer_reference: str = "CUST-0001",
) -> int:
    cur = conn.execute(
        """
        INSERT INTO customer_data (
            customer_reference, gender, senior_citizen, partner, dependents,
            tenure, phone_service, multiple_lines, internet_service,
            online_security, online_backup, device_protection, tech_support,
            streaming_tv, streaming_movies, contract, paperless_billing,
            payment_method, monthly_charges, total_charges, uploaded_by, created_at
        )
        VALUES (?, 'Female', 0, 'Yes', 'No', 12, 'Yes', 'No', 'DSL',
                'Yes', 'No', 'No', 'No', 'No', 'No', 'Month-to-month',
                'Yes', 'Electronic check', 55.5, 666.0, ?, ?)
        """,
        (customer_reference, user_id, utc_now_iso()),
    )
    return int(cur.lastrowid)


@pytest.fixture
def db_conn(tmp_path: Path):
    db_path = tmp_path / "test_churn.db"
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


def test_all_seven_tables_created(db_conn: sqlite3.Connection) -> None:
    rows = db_conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    table_names = {r["name"] for r in rows}
    assert table_names == {
        "users",
        "customer_data",
        "prediction_history",
        "model_metrics",
        "upload_history",
        "user_audit_logs",
        "revoked_tokens",
    }


def test_foreign_keys_enabled_on_connection(db_conn: sqlite3.Connection) -> None:
    fk_state = db_conn.execute("PRAGMA foreign_keys;").fetchone()[0]
    assert fk_state == 1


def test_users_constraints_and_case_insensitive_uniqueness(db_conn: sqlite3.Connection) -> None:
    _create_user(db_conn, email="Alice@Example.com", username="AliceM")

    # Duplicate email ignoring case
    with pytest.raises(sqlite3.IntegrityError):
        _create_user(db_conn, email="alice@example.com", username="OtherUser")

    # Duplicate username ignoring case
    with pytest.raises(sqlite3.IntegrityError):
        _create_user(db_conn, email="other@example.com", username="alicem")

    # Invalid role
    with pytest.raises(sqlite3.IntegrityError):
        _create_user(db_conn, email="badrole@example.com", username=None, role="ADMIN")

    # Invalid is_active value
    with pytest.raises(sqlite3.IntegrityError):
        _create_user(db_conn, email="badactive@example.com", username=None, is_active=2)


def test_user_public_dict_hides_password_hash(db_conn: sqlite3.Connection) -> None:
    user_id = _create_user(db_conn, email="safe@example.com", username=None)
    row = db_conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    user = UserRecord.from_row(row)
    public = user.to_public_dict()
    assert "password_hash" not in public
    assert public["role"] == UserRole.MANAGER.value
    assert public["role_display"] == "Manager"
    assert public["account_status"] == "Active"


def test_customer_reference_allows_multiple_events_and_enforces_fk(
    db_conn: sqlite3.Connection,
) -> None:
    user_id = _create_user(db_conn)
    c1 = _create_customer(db_conn, user_id, customer_reference="CUST-9001")
    c2 = _create_customer(db_conn, user_id, customer_reference="CUST-9001")
    assert c1 != c2

    # Invalid uploaded_by FK rejected
    with pytest.raises(sqlite3.IntegrityError):
        _create_customer(db_conn, 99999, customer_reference="CUST-BAD")


def test_upload_history_count_equations(db_conn: sqlite3.Connection) -> None:
    user_id = _create_user(db_conn)
    now = utc_now_iso()

    # Valid VALIDATED row
    db_conn.execute(
        """
        INSERT INTO upload_history (
            user_id, file_name, file_format, file_size_bytes,
            total_records, valid_records, invalid_records,
            successful_records, failed_records, upload_status, uploaded_at
        )
        VALUES (?, 'batch.csv', 'CSV', 1024, 10, 8, 2, 0, 2, 'VALIDATED', ?)
        """,
        (user_id, now),
    )

    # Bad validation equation: 10 != 7 + 2
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO upload_history (
                user_id, file_name, file_format, file_size_bytes,
                total_records, valid_records, invalid_records,
                successful_records, failed_records, upload_status, uploaded_at
            )
            VALUES (?, 'bad.csv', 'CSV', 1024, 10, 7, 2, 0, 0, 'VALIDATED', ?)
            """,
            (user_id, now),
        )

    # Bad final equation for PARTIAL_SUCCESS: 10 != 6 + 3
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO upload_history (
                user_id, file_name, file_format, file_size_bytes,
                total_records, valid_records, invalid_records,
                successful_records, failed_records, upload_status, uploaded_at
            )
            VALUES (?, 'bad_final.xlsx', 'XLSX', 2048, 10, 8, 2, 6, 3, 'PARTIAL_SUCCESS', ?)
            """,
            (user_id, now),
        )

    # Valid final PARTIAL_SUCCESS: 10 = 8 + 2 and 10 = 7 + 3 (1 valid failed during save)
    db_conn.execute(
        """
        INSERT INTO upload_history (
            user_id, file_name, file_format, file_size_bytes,
            total_records, valid_records, invalid_records,
            successful_records, failed_records, upload_status, uploaded_at
        )
        VALUES (?, 'ok_final.xlsx', 'XLSX', 2048, 10, 8, 2, 7, 3, 'PARTIAL_SUCCESS', ?)
        """,
        (user_id, now),
    )


def test_prediction_history_fks_and_checks(db_conn: sqlite3.Connection) -> None:
    user_id = _create_user(db_conn)
    cust_id = _create_customer(db_conn, user_id)
    now = utc_now_iso()

    # Single prediction with NULL batch_id succeeds
    db_conn.execute(
        """
        INSERT INTO prediction_history (
            customer_id, customer_reference, user_id, predicted_class,
            churn_probability, risk_category, explanation, model_version,
            batch_id, prediction_date
        )
        VALUES (?, 'CUST-0001', ?, 'Yes', 0.82, 'High', '[]', 'v1.0', NULL, ?)
        """,
        (cust_id, user_id, now),
    )

    # Invalid customer_id FK fails
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO prediction_history (
                customer_id, customer_reference, user_id, predicted_class,
                churn_probability, risk_category, explanation, model_version,
                batch_id, prediction_date
            )
            VALUES (9999, 'CUST-0001', ?, 'Yes', 0.82, 'High', '[]', 'v1.0', NULL, ?)
            """,
            (user_id, now),
        )

    # Invalid batch_id FK fails
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO prediction_history (
                customer_id, customer_reference, user_id, predicted_class,
                churn_probability, risk_category, explanation, model_version,
                batch_id, prediction_date
            )
            VALUES (?, 'CUST-0001', ?, 'No', 0.12, 'Low', '[]', 'v1.0', 9999, ?)
            """,
            (cust_id, user_id, now),
        )

    # Invalid predicted_class fails
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO prediction_history (
                customer_id, customer_reference, user_id, predicted_class,
                churn_probability, risk_category, explanation, model_version,
                batch_id, prediction_date
            )
            VALUES (?, 'CUST-0001', ?, 'Churn', 0.82, 'High', '[]', 'v1.0', NULL, ?)
            """,
            (cust_id, user_id, now),
        )

    # Probability out of [0, 1] fails
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO prediction_history (
                customer_id, customer_reference, user_id, predicted_class,
                churn_probability, risk_category, explanation, model_version,
                batch_id, prediction_date
            )
            VALUES (?, 'CUST-0001', ?, 'Yes', 1.5, 'High', '[]', 'v1.0', NULL, ?)
            """,
            (cust_id, user_id, now),
        )


def test_model_metrics_single_selected_constraint(db_conn: sqlite3.Connection) -> None:
    now = utc_now_iso()
    db_conn.execute(
        """
        INSERT INTO model_metrics (
            model_name, model_version, accuracy, precision, recall,
            f1_score, roc_auc, confusion_matrix, evaluation_dataset,
            evaluation_method, evaluation_date, is_selected
        )
        VALUES ('LogisticRegression', 'v1', 0.8, 0.7, 0.75, 0.72, 0.84, '[[1,0],[0,1]]',
                'telco', '80/20 stratified', ?, 1)
        """,
        (now,),
    )
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO model_metrics (
                model_name, model_version, accuracy, precision, recall,
                f1_score, roc_auc, confusion_matrix, evaluation_dataset,
                evaluation_method, evaluation_date, is_selected
            )
            VALUES ('XGBoost', 'v1', 0.82, 0.73, 0.78, 0.75, 0.86, '[[1,0],[0,1]]',
                    'telco', '80/20 stratified', ?, 1)
            """,
            (now,),
        )


def test_audit_log_and_revoked_token_constraints(db_conn: sqlite3.Connection) -> None:
    user_id = _create_user(db_conn)
    now = utc_now_iso()

    # Invalid audit actor FK
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO user_audit_logs (
                actor_user_id, target_user_id, action, details, action_timestamp
            )
            VALUES (9999, ?, 'CREATE_USER', '{}', ?)
            """,
            (user_id, now),
        )

    # Unique token_id in revoked_tokens
    db_conn.execute(
        """
        INSERT INTO revoked_tokens (token_id, user_id, revoked_at, expires_at)
        VALUES ('jti-unique-1', ?, ?, ?)
        """,
        (user_id, now, now),
    )
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO revoked_tokens (token_id, user_id, revoked_at, expires_at)
            VALUES ('jti-unique-1', ?, ?, ?)
            """,
            (user_id, now, now),
        )


def test_transaction_rolls_back_on_error(db_conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        with transaction(db_conn, immediate=True):
            uid = _create_user(db_conn, email="rollback@example.com", username=None)
            # Trigger FK failure inside same transaction
            db_conn.execute(
                """
                INSERT INTO user_audit_logs (
                    actor_user_id, target_user_id, action, details, action_timestamp
                )
                VALUES (999999, ?, 'CREATE_USER', '{}', ?)
                """,
                (uid, utc_now_iso()),
            )

    row = db_conn.execute(
        "SELECT 1 FROM users WHERE email = 'rollback@example.com'"
    ).fetchone()
    assert row is None


def test_label_and_role_display_mappings() -> None:
    assert map_prediction_label("Yes") == "Churn"
    assert map_prediction_label("No") == "No Churn"
    with pytest.raises(ValueError):
        map_prediction_label("Maybe")

    assert get_role_display_name(UserRole.MANAGER) == "Manager"
    assert get_role_display_name("RETENTION_EMPLOYEE") == "Customer Retention Employee"
