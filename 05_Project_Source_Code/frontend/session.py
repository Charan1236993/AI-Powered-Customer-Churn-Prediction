"""Server-side Streamlit session-state authentication and navigation helpers.

Aligned with FRD V1.2 (FR-001, Section 8.1) and TDD V1.4 (Sections 7.3, 12.3, 12.4).
The JWT access token lives strictly in server-side ``st.session_state`` and is
never rendered in the UI or written to logs.
"""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

from frontend.api_client import ApiClientError, ChurnApiClient

ROLE_MANAGER = "MANAGER"
ROLE_RETENTION_EMPLOYEE = "RETENTION_EMPLOYEE"

MANAGER_NAV_ITEMS: tuple[str, ...] = (
    "Dashboard",
    "Analytics",
    "Model Performance",
    "Customer Upload",
    "Single Prediction",
    "Batch Prediction",
    "Prediction History",
    "User Administration",
    "Audit Records",
)

EMPLOYEE_NAV_ITEMS: tuple[str, ...] = (
    "Customer Upload",
    "Single Prediction",
    "Batch Prediction",
    "Prediction Results",
    "Own Prediction History",
)

_AUTH_KEYS = (
    "access_token",
    "user",
    "last_single_prediction",
    "last_upload_result",
    "last_batch_result",
    "nav_selection",
)


def set_authenticated_session(
    state: MutableMapping[str, Any],
    login_response: dict[str, Any],
) -> None:
    """Persist JWT and public user profile in server-side session state."""
    user = dict(login_response.get("user") or {})
    # Defensive strip in case any unexpected key is ever present.
    user.pop("password", None)
    user.pop("password_hash", None)

    state["access_token"] = login_response["access_token"]
    state["user"] = user
    state.pop("logout_notice", None)
    state["nav_selection"] = get_nav_items(user.get("role"))[0]


def clear_auth_state(state: MutableMapping[str, Any]) -> None:
    """Remove authentication token, user info, and cached workflow data."""
    for key in _AUTH_KEYS:
        state.pop(key, None)


def is_authenticated(state: MutableMapping[str, Any]) -> bool:
    return bool(state.get("access_token") and state.get("user"))


def get_token(state: MutableMapping[str, Any]) -> str | None:
    token = state.get("access_token")
    return str(token) if token else None


def get_current_user(state: MutableMapping[str, Any]) -> dict[str, Any]:
    user = state.get("user")
    return user if isinstance(user, dict) else {}


def get_current_role(state: MutableMapping[str, Any]) -> str | None:
    role = get_current_user(state).get("role")
    return str(role) if role else None


def is_manager(state: MutableMapping[str, Any]) -> bool:
    return get_current_role(state) == ROLE_MANAGER


def get_nav_items(role: str | None) -> tuple[str, ...]:
    """Return role-specific navigation menu (UX only; backend enforces security)."""
    if role == ROLE_MANAGER:
        return MANAGER_NAV_ITEMS
    return EMPLOYEE_NAV_ITEMS


def perform_logout(
    state: MutableMapping[str, Any],
    client: ChurnApiClient,
) -> tuple[bool, str]:
    """Execute backend logout revocation, then always clear local session state.

    Never claims successful server-side revocation unless FastAPI explicitly
    confirms ``revoked: true``.
    """
    token = get_token(state)
    revoked_ok = False
    notice_message = "Local session cleared. Server-side token revocation could not be confirmed."

    if token:
        try:
            resp = client.logout(token)
            if resp.get("revoked") is True:
                revoked_ok = True
                notice_message = "You have been logged out securely."
            else:
                notice_message = (
                    "Local session cleared, but server-side token revocation was not confirmed. "
                    "Please sign in again."
                )
        except ApiClientError as exc:
            notice_message = (
                "Local session cleared, but server-side token revocation failed: "
                f"{exc.message}"
            )
    else:
        notice_message = "Local session cleared."

    clear_auth_state(state)
    state["logout_notice"] = {
        "level": "success" if revoked_ok else "warning",
        "message": notice_message,
    }
    return revoked_ok, notice_message


def expire_session_with_notice(
    state: MutableMapping[str, Any],
    message: str = "Your session has expired or is no longer valid. Please sign in again.",
) -> None:
    """Clear local state after a 401 response and display a clear login message."""
    clear_auth_state(state)
    state["logout_notice"] = {"level": "warning", "message": message}
