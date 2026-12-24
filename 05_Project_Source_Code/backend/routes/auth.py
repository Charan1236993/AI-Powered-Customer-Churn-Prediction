"""Authentication REST API routes (POST /auth/login, POST /auth/logout).

Aligned with FRD V1.2 (FR-001, Section 8.1) and TDD V1.4 (Sections 7.1-7.2, 11.2, 11.5).
"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.authentication import (
    InactiveAccountError,
    InvalidCredentialsError,
    TokenRevocationError,
    authenticate_user,
    create_access_token,
    revoke_token,
)
from backend.dependencies import AuthenticatedContext, get_current_auth_context
from database.db_connection import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    """Login payload accepting username or email via ``identifier`` (or explicit field)."""

    identifier: str | None = Field(default=None, description="Username or email address")
    email: str | None = Field(default=None, description="Optional alias for email login")
    username: str | None = Field(default=None, description="Optional alias for username login")
    password: str = Field(..., min_length=1)

    def resolved_identifier(self) -> str:
        for candidate in (self.identifier, self.email, self.username):
            if candidate and candidate.strip():
                return candidate.strip()
        return ""


@router.post("/login", status_code=status.HTTP_200_OK)
def login(
    payload: LoginRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Authenticate an active user and return a signed JWT HS256 access token."""
    identifier = payload.resolved_identifier()
    if not identifier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email is required.",
        )

    try:
        user = authenticate_user(conn, identifier, payload.password)
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InactiveAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        ) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service error.",
        ) from exc

    try:
        token_bundle = create_access_token(user.user_id)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is misconfigured.",
        ) from exc

    return {
        "access_token": token_bundle["access_token"],
        "token_type": token_bundle["token_type"],
        "expires_in": token_bundle["expires_in"],
        "expires_at": token_bundle["expires_at"],
        "user": user.to_public_dict(),
    }


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    auth_context: AuthenticatedContext = Depends(get_current_auth_context),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Revoke the current access token identifier (``jti``) in SQLite.

    Returns success only after the revocation record is committed.
    """
    try:
        revoke_token(
            conn,
            auth_context.token_id,
            auth_context.user.user_id,
            auth_context.expires_at,
        )
    except TokenRevocationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token revocation failed. Server-side logout could not be confirmed.",
        ) from exc

    return {
        "revoked": True,
        "message": "Logout successful.",
    }
