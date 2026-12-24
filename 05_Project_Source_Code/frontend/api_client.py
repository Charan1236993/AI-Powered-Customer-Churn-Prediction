"""Reusable REST API client for Streamlit -> FastAPI communication.

Never connects to SQLite directly. Never logs, prints, or exposes passwords or JWTs.
Uses only the approved TDD Section 11.2 endpoints.
"""

from __future__ import annotations

import os
from typing import Any

import requests

DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT_SECONDS = 30
BATCH_TIMEOUT_SECONDS = 120


class ApiClientError(Exception):
    """Sanitized error returned when a backend API request fails."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        is_connection_error: bool = False,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.is_connection_error = is_connection_error


def get_api_base_url() -> str:
    raw = os.getenv("CHURN_API_BASE_URL", DEFAULT_API_BASE_URL)
    return raw.strip().rstrip("/") or DEFAULT_API_BASE_URL


def _extract_error_message(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return f"Request failed with HTTP status {response.status_code}."

    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail.strip()
        if isinstance(detail, list) and detail:
            # Format FastAPI Pydantic validation messages cleanly without internals.
            parts: list[str] = []
            for item in detail[:3]:
                if isinstance(item, dict):
                    loc = ".".join(str(x) for x in item.get("loc", []) if x != "body")
                    msg = str(item.get("msg", "Invalid input"))
                    parts.append(f"{loc}: {msg}" if loc else msg)
            if parts:
                return "; ".join(parts)
    return f"Request failed with HTTP status {response.status_code}."


class ChurnApiClient:
    """Thin HTTP client wrapping the approved FastAPI backend routes."""

    def __init__(
        self,
        base_url: str | None = None,
        *,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = (base_url or get_api_base_url()).rstrip("/")
        self.timeout = timeout
        self._http = session or requests.Session()

    def _headers(self, token: str | None = None) -> dict[str, str]:
        headers: dict[str, str] = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        timeout: int | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        cleaned_params = (
            {k: v for k, v in params.items() if v is not None and v != ""}
            if params
            else None
        )
        try:
            response = self._http.request(
                method=method,
                url=url,
                headers=self._headers(token),
                json=json_body,
                params=cleaned_params,
                files=files,
                timeout=timeout or self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            raise ApiClientError(
                "The backend API request timed out. Please try again.",
                is_connection_error=True,
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            raise ApiClientError(
                "Unable to reach the backend API service. Ensure the FastAPI server is running.",
                is_connection_error=True,
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise ApiClientError(
                "A communication error occurred while contacting the backend API.",
                is_connection_error=True,
            ) from exc

        if response.status_code >= 400:
            raise ApiClientError(
                _extract_error_message(response),
                status_code=response.status_code,
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise ApiClientError(
                "Received an unexpected response format from the backend API.",
                status_code=response.status_code,
            ) from exc

        return data if isinstance(data, dict) else {"data": data}

    # --- Authentication ---
    def login(self, identifier: str, password: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/auth/login",
            json_body={"identifier": identifier, "password": password},
        )

    def logout(self, token: str) -> dict[str, Any]:
        return self._request("POST", "/auth/logout", token=token)

    # --- Customer Upload & Predictions ---
    def upload_customers(
        self,
        token: str,
        file_name: str,
        file_bytes: bytes,
        content_type: str = "application/octet-stream",
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/customers/upload",
            token=token,
            files={"file": (file_name, file_bytes, content_type)},
            timeout=BATCH_TIMEOUT_SECONDS,
        )

    def predict_single(
        self,
        token: str,
        customer_data: dict[str, Any],
        *,
        include_explanation: bool = True,
        top_k: int = 5,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/predict/single",
            token=token,
            json_body=customer_data,
            params={"include_explanation": include_explanation, "top_k": top_k},
        )

    def predict_batch(
        self,
        token: str,
        upload_id: int,
        *,
        include_explanation: bool = True,
        top_k: int = 5,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/predict/batch",
            token=token,
            json_body={
                "upload_id": upload_id,
                "include_explanation": include_explanation,
                "top_k": top_k,
            },
            timeout=BATCH_TIMEOUT_SECONDS,
        )

    def get_prediction_history(
        self,
        token: str,
        *,
        customer_reference: str | None = None,
        risk_category: str | None = None,
        batch_id: int | None = None,
        user_id: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            "/predictions/history",
            token=token,
            params={
                "customer_reference": customer_reference,
                "risk_category": risk_category,
                "batch_id": batch_id,
                "user_id": user_id,
                "limit": limit,
                "offset": offset,
            },
        )

    # --- Management Dashboard & Model Performance ---
    def get_dashboard_summary(self, token: str) -> dict[str, Any]:
        return self._request("GET", "/dashboard/summary", token=token)

    def get_model_metrics(self, token: str) -> dict[str, Any]:
        return self._request("GET", "/model/metrics", token=token)

    # --- User Administration & Audit Logs ---
    def list_users(self, token: str) -> dict[str, Any]:
        return self._request("GET", "/users", token=token)

    def create_user(
        self,
        token: str,
        *,
        full_name: str,
        email: str,
        password: str,
        role: str,
        username: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "full_name": full_name,
            "email": email,
            "password": password,
            "role": role,
        }
        if username is not None and username.strip():
            body["username"] = username.strip()
        return self._request("POST", "/users", token=token, json_body=body)

    def update_user(
        self,
        token: str,
        user_id: int,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        return self._request("PATCH", f"/users/{user_id}", token=token, json_body=updates)

    def deactivate_user(self, token: str, user_id: int) -> dict[str, Any]:
        return self._request("PATCH", f"/users/{user_id}/deactivate", token=token)

    def get_audit_logs(
        self,
        token: str,
        *,
        actor_user_id: int | None = None,
        target_user_id: int | None = None,
        action: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            "/users/audit-logs",
            token=token,
            params={
                "actor_user_id": actor_user_id,
                "target_user_id": target_user_id,
                "action": action,
                "limit": limit,
                "offset": offset,
            },
        )
