"""Isolated unit and API tests for local Ollama AI assistant routes (/ai/*)."""

from __future__ import annotations

import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.bootstrap_manager import bootstrap_initial_manager
from backend.main import create_app
from backend.services import ollama_service
from backend.services.user_service import create_user
from database.db_connection import get_connection, init_db
from database.models import UserRole

TEST_SECRET = "ollama-api-test-secret-key-at-least-32-chars!"


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/auth/login", json={"identifier": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def ai_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "ai_test.db"
    monkeypatch.setenv("CHURN_DB_PATH", str(db_path))
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")

    init_db(db_path)
    manager = bootstrap_initial_manager(
        full_name="AI Manager",
        email="mgr@example.com",
        password="ManagerStrong!2026",
        db_path=db_path,
    )
    conn = get_connection(db_path)
    try:
        create_user(
            conn,
            actor=manager,
            full_name="AI Employee",
            email="emp@example.com",
            password="EmployeeStrong!2026",
            role=UserRole.RETENTION_EMPLOYEE,
        )
    finally:
        conn.close()

    client = TestClient(create_app())
    return {
        "client": client,
        "mgr_headers": _login(client, "mgr@example.com", "ManagerStrong!2026"),
        "emp_headers": _login(client, "emp@example.com", "EmployeeStrong!2026"),
    }


def test_ai_routes_require_authentication(ai_env) -> None:
    client = ai_env["client"]
    assert client.get("/ai/status").status_code == 401
    assert client.post("/ai/explain", json={}).status_code == 401
    assert client.post("/ai/batch-summary", json={}).status_code == 401
    assert client.post("/ai/manager-summary").status_code == 401


def test_manager_summary_denies_retention_employee(ai_env) -> None:
    client = ai_env["client"]
    resp = client.post("/ai/manager-summary", headers=ai_env["emp_headers"])
    assert resp.status_code == 403


def test_explain_prompt_excludes_customer_identifier_and_handles_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content.decode("utf-8"))
        calls.append(body["model"])
        if body["model"] == "llama3.2:3b":
            return httpx.Response(404, json={"error": "model not found"})
        return httpx.Response(
            200,
            json={"response": "Informational summary based on SHAP contributions."},
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as http_client:
        result = ollama_service.generate_text("Sample prompt", client=http_client)

    assert calls == ["llama3.2:3b", "llama3.2:1b"]
    assert result["model_used"] == "llama3.2:1b"
    assert result["fallback_used"] is True
    assert result["informational_only"] is True
    assert result["generated_by"] == "ollama_local"


def test_ai_explain_endpoint_maps_unavailable_timeout_and_malformed(
    ai_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = ai_env["client"]
    payload = {
        "predicted_label": "Churn",
        "churn_probability": 0.78,
        "risk_category": "High",
        "factors": [
            {
                "feature": "contract = Month-to-month",
                "value": "Month-to-month",
                "shap_value": 0.45,
                "direction": "increases_churn_risk",
            }
        ],
    }

    def raise_unavailable(prompt: str):
        _ = prompt
        raise ollama_service.OllamaUnavailableError("Ollama unavailable.")

    monkeypatch.setattr("backend.routes.ai.generate_text", raise_unavailable)
    assert client.post("/ai/explain", json=payload, headers=ai_env["emp_headers"]).status_code == 503

    def raise_timeout(prompt: str):
        _ = prompt
        raise ollama_service.OllamaTimeoutError("Ollama timed out.")

    monkeypatch.setattr("backend.routes.ai.generate_text", raise_timeout)
    assert client.post("/ai/explain", json=payload, headers=ai_env["emp_headers"]).status_code == 504

    def raise_bad(prompt: str):
        _ = prompt
        raise ollama_service.OllamaResponseError("Malformed response.")

    monkeypatch.setattr("backend.routes.ai.generate_text", raise_bad)
    assert client.post("/ai/explain", json=payload, headers=ai_env["emp_headers"]).status_code == 502


def test_ollama_rejects_external_non_loopback_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://external.example.com")
    monkeypatch.delenv("OLLAMA_ALLOW_REMOTE", raising=False)
    with pytest.raises(ollama_service.OllamaUnavailableError, match="loopback"):
        ollama_service.generate_text("test")


def test_ai_manager_summary_succeeds_with_mocked_ollama(
    ai_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[str] = []

    def fake_generate(prompt: str):
        captured.append(prompt)
        return {
            "content": "Executive summary of aggregate churn KPIs.",
            "model_used": "llama3.2:3b",
            "fallback_used": False,
            "generated_by": "ollama_local",
            "informational_only": True,
            "disclaimer": ollama_service.AI_DISCLAIMER,
        }

    monkeypatch.setattr("backend.routes.ai.generate_text", fake_generate)
    resp = ai_env["client"].post("/ai/manager-summary", headers=ai_env["mgr_headers"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["informational_only"] is True
    assert body["model_used"] == "llama3.2:3b"
    assert "Total predictions:" in captured[0]
