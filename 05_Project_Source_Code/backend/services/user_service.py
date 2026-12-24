"""User administration service with transactional audit logging and safety rules.

Aligned with FRD V1.2 (FR-014, Section 8.2) and TDD V1.4 (Sections 6.2, 7.5, 13.5).
Approved Manager safety rules enforced:
- Manager-controlled password reset supported via update operation (audited
  without logging password or hash).
- Prevent self-deactivation.
- Prevent deactivation or role demotion of the last active Manager account.
"""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from backend.authentication import hash_password, validate_password_policy
from backend.services.audit_service import record_audit_log
from database.db_connection import transaction, utc_now_iso
from database.models import AuditAction, UserRecord, UserRole

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserServiceError(Exception):
    """Base error for user administration operations."""


class UserNotFoundError(UserServiceError):
    """Raised when the target user account does not exist."""


class DuplicateUserError(UserServiceError):
    """Raised when email or username conflicts with an existing user."""


class UserValidationError(UserServiceError):
    """Raised when supplied user account inputs are invalid."""


class ManagerSafetyError(UserServiceError):
    """Raised when an operation violates Manager account safety rules."""


def _normalize_full_name(full_name: str) -> str:
    cleaned = (full_name or "").strip()
    if not cleaned:
        raise UserValidationError("Full name is required.")
    return cleaned


def _normalize_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not cleaned or not EMAIL_PATTERN.match(cleaned):
        raise UserValidationError("A valid email address is required.")
    return cleaned


def _normalize_username(username: str | None) -> str | None:
    if username is None:
        return None
    cleaned = username.strip()
    return cleaned if cleaned else None


def _parse_role(role: UserRole | str) -> UserRole:
    if isinstance(role, UserRole):
        return role
    try:
        return UserRole(str(role).strip())
    except ValueError as exc:
        raise UserValidationError(
            "Invalid role. Allowed values are MANAGER and RETENTION_EMPLOYEE."
        ) from exc


def _count_active_managers(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM users WHERE role = ? AND is_active = 1",
        (UserRole.MANAGER.value,),
    ).fetchone()
    return int(row["cnt"])


def list_users(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Return all registered users safely without password hashes."""
    rows = conn.execute("SELECT * FROM users ORDER BY user_id ASC").fetchall()
    return [UserRecord.from_row(row).to_public_dict() for row in rows]


def get_user_by_id(conn: sqlite3.Connection, user_id: int) -> UserRecord:
    """Retrieve a user record by primary key or raise ``UserNotFoundError``."""
    row = conn.execute(
        "SELECT * FROM users WHERE user_id = ? LIMIT 1",
        (user_id,),
    ).fetchone()
    if row is None:
        raise UserNotFoundError("User account not found.")
    return UserRecord.from_row(row)


def create_user(
    conn: sqlite3.Connection,
    *,
    actor: UserRecord,
    full_name: str,
    email: str,
    password: str,
    role: UserRole | str,
    username: str | None = None,
) -> dict[str, Any]:
    """Create a new user account and write its audit record atomically."""
    cleaned_name = _normalize_full_name(full_name)
    cleaned_email = _normalize_email(email)
    cleaned_username = _normalize_username(username)
    parsed_role = _parse_role(role)

    try:
        validate_password_policy(password)
    except ValueError as exc:
        raise UserValidationError(str(exc)) from exc

    # Hash before acquiring the SQLite write lock.
    password_hash = hash_password(password)
    now = utc_now_iso()

    try:
        with transaction(conn, immediate=True):
            email_conflict = conn.execute(
                "SELECT 1 FROM users WHERE LOWER(email) = LOWER(?) LIMIT 1",
                (cleaned_email,),
            ).fetchone()
            if email_conflict is not None:
                raise DuplicateUserError("An account with this email already exists.")

            if cleaned_username is not None:
                username_conflict = conn.execute(
                    """
                    SELECT 1 FROM users
                    WHERE username IS NOT NULL AND LOWER(username) = LOWER(?)
                    LIMIT 1
                    """,
                    (cleaned_username,),
                ).fetchone()
                if username_conflict is not None:
                    raise DuplicateUserError("An account with this username already exists.")

            cursor = conn.execute(
                """
                INSERT INTO users (
                    full_name, username, email, password_hash, role,
                    is_active, created_at, updated_at, created_by, updated_by
                )
                VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
                """,
                (
                    cleaned_name,
                    cleaned_username,
                    cleaned_email,
                    password_hash,
                    parsed_role.value,
                    now,
                    now,
                    actor.user_id,
                    actor.user_id,
                ),
            )
            new_user_id = int(cursor.lastrowid)

            record_audit_log(
                conn,
                actor_user_id=actor.user_id,
                target_user_id=new_user_id,
                action=AuditAction.CREATE_USER,
                details={
                    "full_name": cleaned_name,
                    "email": cleaned_email,
                    "username": cleaned_username,
                    "role": parsed_role.value,
                    "account_status": "Active",
                },
                action_timestamp=now,
            )

            created = get_user_by_id(conn, new_user_id)
            return created.to_public_dict()
    except sqlite3.IntegrityError as exc:
        raise DuplicateUserError("Duplicate username or email.") from exc


def update_user(
    conn: sqlite3.Connection,
    *,
    actor: UserRecord,
    target_user_id: int,
    full_name: str | None = None,
    email: str | None = None,
    username: str | None = None,
    role: UserRole | str | None = None,
    password: str | None = None,
    update_username: bool = False,
) -> dict[str, Any]:
    """Update permitted user fields, role, or reset password transactionally."""
    has_profile_input = full_name is not None or email is not None or update_username
    if not has_profile_input and role is None and password is None:
        raise UserValidationError("No fields provided for update.")

    new_name = _normalize_full_name(full_name) if full_name is not None else None
    new_email = _normalize_email(email) if email is not None else None
    new_username = _normalize_username(username) if update_username else None
    new_role = _parse_role(role) if role is not None else None

    new_password_hash: str | None = None
    if password is not None:
        try:
            validate_password_policy(password)
        except ValueError as exc:
            raise UserValidationError(str(exc)) from exc
        new_password_hash = hash_password(password)

    now = utc_now_iso()

    try:
        with transaction(conn, immediate=True):
            target = get_user_by_id(conn, target_user_id)

            final_name = new_name if new_name is not None else target.full_name
            final_email = new_email if new_email is not None else target.email
            final_username = new_username if update_username else target.username
            final_role = new_role if new_role is not None else target.role

            if new_email is not None and new_email.lower() != target.email.lower():
                conflict = conn.execute(
                    """
                    SELECT 1 FROM users
                    WHERE LOWER(email) = LOWER(?) AND user_id != ?
                    LIMIT 1
                    """,
                    (new_email, target_user_id),
                ).fetchone()
                if conflict is not None:
                    raise DuplicateUserError("An account with this email already exists.")

            if update_username and final_username is not None:
                if target.username is None or final_username.lower() != target.username.lower():
                    conflict = conn.execute(
                        """
                        SELECT 1 FROM users
                        WHERE username IS NOT NULL
                          AND LOWER(username) = LOWER(?)
                          AND user_id != ?
                        LIMIT 1
                        """,
                        (final_username, target_user_id),
                    ).fetchone()
                    if conflict is not None:
                        raise DuplicateUserError("An account with this username already exists.")

            role_changed = final_role != target.role
            if (
                role_changed
                and target.role == UserRole.MANAGER
                and final_role != UserRole.MANAGER
                and target.is_active
                and _count_active_managers(conn) <= 1
            ):
                raise ManagerSafetyError("Cannot demote the last active Manager account.")

            profile_changes: dict[str, dict[str, Any]] = {}
            if final_name != target.full_name:
                profile_changes["full_name"] = {"old": target.full_name, "new": final_name}
            if final_email != target.email:
                profile_changes["email"] = {"old": target.email, "new": final_email}
            if final_username != target.username:
                profile_changes["username"] = {"old": target.username, "new": final_username}

            password_reset = new_password_hash is not None
            if not profile_changes and not role_changed and not password_reset:
                return target.to_public_dict()

            conn.execute(
                """
                UPDATE users
                SET full_name = ?,
                    email = ?,
                    username = ?,
                    role = ?,
                    password_hash = ?,
                    updated_at = ?,
                    updated_by = ?
                WHERE user_id = ?
                """,
                (
                    final_name,
                    final_email,
                    final_username,
                    final_role.value,
                    new_password_hash if new_password_hash is not None else target.password_hash,
                    now,
                    actor.user_id,
                    target_user_id,
                ),
            )

            if profile_changes:
                record_audit_log(
                    conn,
                    actor_user_id=actor.user_id,
                    target_user_id=target_user_id,
                    action=AuditAction.UPDATE_USER,
                    details={"changes": profile_changes},
                    action_timestamp=now,
                )

            if role_changed:
                record_audit_log(
                    conn,
                    actor_user_id=actor.user_id,
                    target_user_id=target_user_id,
                    action=AuditAction.ROLE_CHANGE,
                    details={
                        "previous_role": target.role.value,
                        "new_role": final_role.value,
                    },
                    action_timestamp=now,
                )

            if password_reset:
                record_audit_log(
                    conn,
                    actor_user_id=actor.user_id,
                    target_user_id=target_user_id,
                    action=AuditAction.PASSWORD_RESET,
                    details={"reset_by_manager": True},
                    action_timestamp=now,
                )

            updated = get_user_by_id(conn, target_user_id)
            return updated.to_public_dict()
    except sqlite3.IntegrityError as exc:
        raise DuplicateUserError("Duplicate username or email.") from exc


def deactivate_user(
    conn: sqlite3.Connection,
    *,
    actor: UserRecord,
    target_user_id: int,
) -> dict[str, Any]:
    """Deactivate a user account transactionally while enforcing safety rules."""
    if actor.user_id == target_user_id:
        raise ManagerSafetyError("Managers cannot deactivate their own account.")

    now = utc_now_iso()
    with transaction(conn, immediate=True):
        target = get_user_by_id(conn, target_user_id)

        if not target.is_active:
            raise UserValidationError("User account is already deactivated.")

        if target.role == UserRole.MANAGER and _count_active_managers(conn) <= 1:
            raise ManagerSafetyError("Cannot deactivate the last active Manager account.")

        conn.execute(
            """
            UPDATE users
            SET is_active = 0,
                updated_at = ?,
                updated_by = ?
            WHERE user_id = ?
            """,
            (now, actor.user_id, target_user_id),
        )

        record_audit_log(
            conn,
            actor_user_id=actor.user_id,
            target_user_id=target_user_id,
            action=AuditAction.DEACTIVATE_USER,
            details={
                "email": target.email,
                "role": target.role.value,
                "previous_status": "Active",
                "new_status": "Inactive",
            },
            action_timestamp=now,
        )

        updated = get_user_by_id(conn, target_user_id)
        return updated.to_public_dict()
