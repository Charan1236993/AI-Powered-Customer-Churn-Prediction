"""FastAPI authentication, token-revocation, and role-based access dependencies.

Verification order enforced on every protected request (TDD Section 7.7):
1. Extract Bearer token from Authorization header.
2. Verify JWT HS256 signature, algorithm, expiry, and required claims.
3. Verify token identifier (jti) is not in ``revoked_tokens``.
4. Fetch current user record from SQLite (never trust frontend/token role).
5. Verify account is active (``is_active == 1``).
6. Verify required role permissions and record ownership.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.authentication import (
    ExpiredTokenError,
    InvalidTokenError,
    decode_access_token,
    is_token_revoked,
)
from database.db_connection import get_db
from database.models import UserRecord, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedContext:
    """Current authenticated user together with validated token metadata."""

    user: UserRecord
    token_id: str
    expires_at: str


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _forbidden(detail: str = "Insufficient permissions.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=detail,
    )


def get_current_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    conn: sqlite3.Connection = Depends(get_db),
) -> AuthenticatedContext:
    """Validate Bearer token, check revocation, and load fresh user status/role."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Authentication credentials were not provided.")

    token = credentials.credentials
    try:
        claims = decode_access_token(token)
    except ExpiredTokenError as exc:
        raise _unauthorized("Authentication token has expired.") from exc
    except InvalidTokenError as exc:
        raise _unauthorized("Invalid authentication token.") from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is misconfigured.",
        ) from exc

    if is_token_revoked(conn, claims["jti"]):
        raise _unauthorized("Authentication token has been revoked.")

    row = conn.execute(
        "SELECT * FROM users WHERE user_id = ? LIMIT 1",
        (claims["user_id"],),
    ).fetchone()
    if row is None:
        raise _unauthorized("Invalid authentication token.")

    user = UserRecord.from_row(row)
    if not user.is_active:
        raise _unauthorized("User account is deactivated.")

    return AuthenticatedContext(
        user=user,
        token_id=claims["jti"],
        expires_at=claims["expires_at"],
    )


def get_current_user(
    auth_context: AuthenticatedContext = Depends(get_current_auth_context),
) -> UserRecord:
    """Return the freshly loaded active user for the current request."""
    return auth_context.user


def require_roles(*allowed_roles: UserRole) -> Callable[[UserRecord], UserRecord]:
    """Dependency factory enforcing backend role checks using current DB role."""
    allowed_set = set(allowed_roles)

    def _role_checker(current_user: UserRecord = Depends(get_current_user)) -> UserRecord:
        if current_user.role not in allowed_set:
            raise _forbidden("You do not have permission to access this resource.")
        return current_user

    return _role_checker


require_manager = require_roles(UserRole.MANAGER)
require_any_authenticated_role = require_roles(
    UserRole.MANAGER,
    UserRole.RETENTION_EMPLOYEE,
)


def require_record_owner_or_manager(
    current_user: UserRecord,
    owner_user_id: int,
) -> None:
    """Enforce record-level ownership for Retention Employees."""
    if current_user.role == UserRole.MANAGER:
        return
    if current_user.user_id != owner_user_id:
        raise _forbidden("You do not have permission to access this record.")
