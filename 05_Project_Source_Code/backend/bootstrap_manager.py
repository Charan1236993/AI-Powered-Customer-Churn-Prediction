"""Secure one-time CLI bootstrap for provisioning the initial MANAGER account.

Aligned with FRD V1.2 (FR-014) and TDD V1.4 (Sections 7.6, 13.6):
- No public registration endpoint and no hardcoded default password.
- Uses Argon2 password hashing and configurable password policy validation.
- Executes check-and-insert inside a SQLite ``BEGIN IMMEDIATE`` transaction so
  concurrent bootstrap attempts cannot create multiple initial Managers.
- Permanently disabled once any ``MANAGER`` row exists (active OR deactivated).
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parent.parent
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.authentication import hash_password, validate_password_policy
from database.db_connection import get_connection, init_db, transaction, utc_now_iso
from database.models import AuditAction, UserRecord, UserRole

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class BootstrapError(Exception):
    """Base exception for initial Manager provisioning failures."""


class BootstrapDisabledError(BootstrapError):
    """Raised when a Manager account already exists (active or deactivated)."""


class BootstrapValidationError(BootstrapError):
    """Raised when supplied initial Manager details are invalid."""


def _validate_bootstrap_inputs(
    full_name: str,
    email: str,
    password: str,
    username: str | None,
) -> tuple[str, str, str | None]:
    cleaned_name = (full_name or "").strip()
    if not cleaned_name:
        raise BootstrapValidationError("Full name is required.")

    cleaned_email = (email or "").strip().lower()
    if not cleaned_email or not EMAIL_PATTERN.match(cleaned_email):
        raise BootstrapValidationError("A valid email address is required.")

    cleaned_username: str | None = None
    if username is not None and username.strip():
        cleaned_username = username.strip()

    try:
        validate_password_policy(password)
    except ValueError as exc:
        raise BootstrapValidationError(str(exc)) from exc

    return cleaned_name, cleaned_email, cleaned_username


def bootstrap_initial_manager(
    *,
    full_name: str,
    email: str,
    password: str,
    username: str | None = None,
    db_path: Path | str | None = None,
) -> UserRecord:
    """Create the very first ``MANAGER`` account atomically.

    Raises:
        BootstrapValidationError: If inputs fail validation.
        BootstrapDisabledError: If any ``MANAGER`` row already exists (even inactive).
        BootstrapError: If the database insert fails unexpectedly.
    """
    cleaned_name, cleaned_email, cleaned_username = _validate_bootstrap_inputs(
        full_name=full_name,
        email=email,
        password=password,
        username=username,
    )

    # Hash before acquiring the SQLite write lock to minimize lock duration.
    password_hash = hash_password(password)
    now = utc_now_iso()

    init_db(db_path)
    conn = get_connection(db_path)
    try:
        with transaction(conn, immediate=True):
            existing_manager = conn.execute(
                "SELECT 1 FROM users WHERE role = ? LIMIT 1",
                (UserRole.MANAGER.value,),
            ).fetchone()
            if existing_manager is not None:
                raise BootstrapDisabledError(
                    "Initial Manager provisioning is permanently disabled because "
                    "a Manager account already exists."
                )

            cursor = conn.execute(
                """
                INSERT INTO users (
                    full_name, username, email, password_hash, role,
                    is_active, created_at, updated_at, created_by, updated_by
                )
                VALUES (?, ?, ?, ?, ?, 1, ?, ?, NULL, NULL)
                """,
                (
                    cleaned_name,
                    cleaned_username,
                    cleaned_email,
                    password_hash,
                    UserRole.MANAGER.value,
                    now,
                    now,
                ),
            )
            user_id = int(cursor.lastrowid)

            audit_details = json.dumps(
                {
                    "source": "initial_cli_bootstrap",
                    "role": UserRole.MANAGER.value,
                    "email": cleaned_email,
                }
            )
            conn.execute(
                """
                INSERT INTO user_audit_logs (
                    actor_user_id, target_user_id, action, details, action_timestamp
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    user_id,
                    AuditAction.CREATE_USER.value,
                    audit_details,
                    now,
                ),
            )

            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ? LIMIT 1",
                (user_id,),
            ).fetchone()
            return UserRecord.from_row(row)
    except BootstrapError:
        raise
    except sqlite3.IntegrityError as exc:
        raise BootstrapValidationError(
            "Unable to create initial Manager account due to duplicate or invalid account data."
        ) from exc
    except sqlite3.Error as exc:
        raise BootstrapError("Database error during initial Manager provisioning.") from exc
    finally:
        conn.close()


def _prompt_password() -> str:
    password = getpass.getpass("Initial Manager password: ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        raise BootstrapValidationError("Passwords do not match.")
    return password


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "One-time CLI bootstrap to provision the initial MANAGER account. "
            "No password flag is accepted on the command line for security."
        )
    )
    parser.add_argument("--full-name", help="Full name of the initial Manager")
    parser.add_argument("--email", help="Email address of the initial Manager")
    parser.add_argument("--username", help="Optional username of the initial Manager")
    parser.add_argument(
        "--db-path",
        help="Optional SQLite database path override (defaults to CHURN_DB_PATH or app DB)",
    )
    args = parser.parse_args(argv)

    try:
        full_name = args.full_name if args.full_name is not None else input("Full name: ")
        email = args.email if args.email is not None else input("Email: ")
        username = args.username
        if username is None and sys.stdin.isatty() and args.email is None:
            raw_username = input("Username (optional, press Enter to skip): ").strip()
            username = raw_username or None

        env_password = os.getenv("INITIAL_MANAGER_PASSWORD")
        password = env_password if env_password is not None else _prompt_password()

        manager = bootstrap_initial_manager(
            full_name=full_name,
            email=email,
            password=password,
            username=username,
            db_path=args.db_path,
        )
    except BootstrapError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nERROR: Initial Manager provisioning cancelled.", file=sys.stderr)
        return 1

    print(
        "Initial Manager account created successfully. "
        f"user_id={manager.user_id}, email={manager.email}, role={manager.role.value}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
