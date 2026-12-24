"""Manager-only User Administration API routes.

Endpoints (TDD Section 11.2):
- GET    /users
- POST   /users
- PATCH  /users/{user_id}
- PATCH  /users/{user_id}/deactivate
"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.dependencies import require_manager
from backend.services.user_service import (
    DuplicateUserError,
    ManagerSafetyError,
    UserNotFoundError,
    UserValidationError,
    create_user,
    deactivate_user,
    list_users,
    update_user,
)
from database.db_connection import get_db
from database.models import UserRecord, UserRole

router = APIRouter(prefix="/users", tags=["User Administration"])


class CreateUserRequest(BaseModel):
    full_name: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    username: str | None = Field(default=None)
    password: str = Field(..., min_length=1)
    role: UserRole


class UpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None)
    email: str | None = Field(default=None)
    username: str | None = Field(default=None)
    role: UserRole | None = Field(default=None)
    password: str | None = Field(default=None, description="Manager-controlled password reset")


@router.get("", status_code=status.HTTP_200_OK)
def get_users_route(
    current_manager: UserRecord = Depends(require_manager),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """List registered user accounts without exposing password hashes."""
    _ = current_manager
    try:
        users = list_users(conn)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve user accounts.",
        ) from exc
    return {"users": users, "total": len(users)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user_route(
    payload: CreateUserRequest,
    current_manager: UserRecord = Depends(require_manager),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Create a new application user account (Manager only)."""
    try:
        return create_user(
            conn,
            actor=current_manager,
            full_name=payload.full_name,
            email=payload.email,
            username=payload.username,
            password=payload.password,
            role=payload.role,
        )
    except (DuplicateUserError, UserValidationError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create user account.",
        ) from exc


@router.patch("/{user_id}", status_code=status.HTTP_200_OK)
def update_user_route(
    user_id: int,
    payload: UpdateUserRequest,
    current_manager: UserRecord = Depends(require_manager),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Update permitted user details, assign role, or reset password (Manager only)."""
    try:
        return update_user(
            conn,
            actor=current_manager,
            target_user_id=user_id,
            full_name=payload.full_name,
            email=payload.email,
            username=payload.username,
            role=payload.role,
            password=payload.password,
            update_username="username" in payload.model_fields_set,
        )
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (DuplicateUserError, UserValidationError, ManagerSafetyError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update user account.",
        ) from exc


@router.patch("/{user_id}/deactivate", status_code=status.HTTP_200_OK)
def deactivate_user_route(
    user_id: int,
    current_manager: UserRecord = Depends(require_manager),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Deactivate an existing user account (Manager only)."""
    try:
        return deactivate_user(conn, actor=current_manager, target_user_id=user_id)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (UserValidationError, ManagerSafetyError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to deactivate user account.",
        ) from exc
