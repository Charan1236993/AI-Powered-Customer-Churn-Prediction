"""Isolated local Ollama LLM integration service.

Security and ML guardrails:
- Communicates only with a local loopback Ollama endpoint by default
  (http://127.0.0.1:11434) so customer metrics are never sent to external APIs.
- Completely decoupled from the ML prediction pipeline, SHAP calculation, and
  database persistence. Never modifies predicted_class, churn_probability,
  risk_category, or risk thresholds.
- Prompts contain strictly anonymized aggregate counts or SHAP factor summaries
  (never customer identifiers, names, emails, or credentials).
- All outputs are informational explanations/summaries only; final retention
  decisions remain with authorized human staff.
"""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlparse

import httpx

DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_PRIMARY_MODEL = "llama3.2:3b"
DEFAULT_FALLBACK_MODEL = "llama3.2:1b"
DEFAULT_TIMEOUT_SECONDS = 45.0

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

AI_DISCLAIMER = (
    "AI-generated informational text from local Ollama. It does not prove "
    "causation, does not modify ML prediction outputs or risk tiers, and does "
    "not approve or reject any retention action."
)

SYSTEM_PROMPT = (
    "You are an informational assistant for a customer churn decision-support "
    "system. Explain or summarize only the structured facts provided. Never "
    "claim causation from SHAP factors, never invent numbers, never alter the "
    "churn label, probability, or risk category, and never instruct automatic "
    "account cancellation or customer contact. Keep responses concise, factual, "
    "and in plain English."
)


class OllamaServiceError(Exception):
    """Base error for local Ollama integration failures."""


class OllamaUnavailableError(OllamaServiceError):
    """Raised when Ollama is unreachable or configured to a disallowed host."""


class OllamaTimeoutError(OllamaServiceError):
    """Raised when a local Ollama generation request times out."""


class OllamaResponseError(OllamaServiceError):
    """Raised when Ollama returns a malformed, empty, or unexpected response."""


def _get_config() -> tuple[str, str, str, float]:
    base_url = (
        os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL).strip().rstrip("/")
        or DEFAULT_OLLAMA_BASE_URL
    )
    allow_remote = os.getenv("OLLAMA_ALLOW_REMOTE", "").strip() == "1"
    parsed = urlparse(base_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or (not allow_remote and host not in _LOOPBACK_HOSTS):
        raise OllamaUnavailableError(
            "Ollama endpoint must use a local loopback address (127.0.0.1, localhost, or ::1)."
        )

    primary_model = os.getenv("OLLAMA_PRIMARY_MODEL", DEFAULT_PRIMARY_MODEL).strip() or DEFAULT_PRIMARY_MODEL
    fallback_model = os.getenv("OLLAMA_FALLBACK_MODEL", DEFAULT_FALLBACK_MODEL).strip() or DEFAULT_FALLBACK_MODEL

    raw_timeout = os.getenv("OLLAMA_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)).strip()
    try:
        timeout = max(1.0, float(raw_timeout))
    except ValueError:
        timeout = DEFAULT_TIMEOUT_SECONDS

    return base_url, primary_model, fallback_model, timeout


def check_ollama_status(client: httpx.Client | None = None) -> dict[str, Any]:
    """Check local Ollama reachability and installed model names."""
    base_url, primary_model, fallback_model, timeout = _get_config()
    owns_client = client is None
    http_client = client if client is not None else httpx.Client(timeout=min(timeout, 5.0))
    try:
        resp = http_client.get(f"{base_url}/api/tags")
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("models", []), list):
            raise OllamaResponseError("Ollama returned an unexpected model list format.")
        installed = [
            str(item["name"])
            for item in payload.get("models", [])
            if isinstance(item, dict) and "name" in item
        ]
        active_model: str | None = None
        if primary_model in installed:
            active_model = primary_model
        elif fallback_model in installed:
            active_model = fallback_model

        return {
            "available": active_model is not None,
            "primary_model": primary_model,
            "fallback_model": fallback_model,
            "active_model": active_model,
            "installed_models": installed,
            "disclaimer": AI_DISCLAIMER,
            "message": (
                f"Local Ollama reachable. Ready with {active_model}."
                if active_model
                else "Local Ollama is reachable, but neither configured model is installed."
            ),
        }
    except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPError):
        return {
            "available": False,
            "primary_model": primary_model,
            "fallback_model": fallback_model,
            "active_model": None,
            "installed_models": [],
            "disclaimer": AI_DISCLAIMER,
            "message": "Local Ollama service is currently unavailable.",
        }
    except ValueError as exc:
        raise OllamaResponseError("Ollama returned invalid JSON.") from exc
    finally:
        if owns_client:
            http_client.close()


def _call_generate(
    http_client: httpx.Client,
    *,
    base_url: str,
    model_name: str,
    prompt: str,
) -> tuple[bool, str | None]:
    """Send one /api/generate call. Returns (found_model, generated_text)."""
    resp = http_client.post(
        f"{base_url}/api/generate",
        json={
            "model": model_name,
            "system": SYSTEM_PROMPT,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.2,
                "num_predict": 320,
            },
        },
    )
    if resp.status_code == 404:
        return False, None
    resp.raise_for_status()

    try:
        data = resp.json()
    except ValueError as exc:
        raise OllamaResponseError("Ollama returned malformed JSON.") from exc

    if not isinstance(data, dict):
        raise OllamaResponseError("Ollama returned an unexpected response payload.")

    text = data.get("response")
    if not isinstance(text, str) or not text.strip():
        error_msg = str(data.get("error", "")).lower()
        if "not found" in error_msg:
            return False, None
        raise OllamaResponseError("Ollama returned an empty response.")

    return True, text.strip()


def generate_text(
    prompt: str,
    *,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Generate informational text via local Ollama with primary->fallback support."""
    base_url, primary_model, fallback_model, timeout = _get_config()
    owns_client = client is None
    http_client = client if client is not None else httpx.Client(timeout=timeout)
    try:
        try:
            found, text = _call_generate(
                http_client,
                base_url=base_url,
                model_name=primary_model,
                prompt=prompt,
            )
            if found and text is not None:
                return {
                    "content": text,
                    "model_used": primary_model,
                    "fallback_used": False,
                    "generated_by": "ollama_local",
                    "informational_only": True,
                    "disclaimer": AI_DISCLAIMER,
                }

            if fallback_model != primary_model:
                fb_found, fb_text = _call_generate(
                    http_client,
                    base_url=base_url,
                    model_name=fallback_model,
                    prompt=prompt,
                )
                if fb_found and fb_text is not None:
                    return {
                        "content": fb_text,
                        "model_used": fallback_model,
                        "fallback_used": True,
                        "generated_by": "ollama_local",
                        "informational_only": True,
                        "disclaimer": AI_DISCLAIMER,
                    }

            raise OllamaUnavailableError(
                f"Configured Ollama models ({primary_model}, {fallback_model}) are not available locally."
            )
        except httpx.TimeoutException as exc:
            raise OllamaTimeoutError(
                "Local Ollama generation timed out. Existing ML results remain valid."
            ) from exc
        except httpx.ConnectError as exc:
            raise OllamaUnavailableError(
                "Local Ollama service is unavailable. Ensure Ollama is running locally."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaResponseError(
                f"Local Ollama returned HTTP status {exc.response.status_code}."
            ) from exc
    finally:
        if owns_client:
            http_client.close()


def build_prediction_explanation_prompt(
    *,
    predicted_label: str,
    churn_probability: float,
    risk_category: str,
    factors: list[dict[str, Any]],
) -> str:
    factor_lines = [
        (
            f"- {f['feature']} (value: {f.get('value', 'N/A')}): "
            f"SHAP {float(f['shap_value']):+.6f} ({f['direction']})"
        )
        for f in factors[:10]
    ]
    factors_block = "\n".join(factor_lines) if factor_lines else "- No SHAP factors supplied."
    return (
        "Explain this single customer churn prediction in 3 to 5 clear sentences "
        "for a retention employee. Do not use any customer identifier. State that "
        "SHAP factors are model contributions, not causal proof.\n\n"
        f"Predicted label: {predicted_label}\n"
        f"Churn probability: {churn_probability * 100:.2f}%\n"
        f"Risk category: {risk_category}\n"
        "Contributing SHAP factors:\n"
        f"{factors_block}\n"
    )


def build_batch_summary_prompt(stats: dict[str, Any]) -> str:
    return (
        "Summarize this completed batch churn prediction run in 3 to 5 concise "
        "sentences for a retention employee using only the counts below.\n\n"
        f"Upload status: {stats['upload_status']}\n"
        f"Total rows: {stats['total_records']}\n"
        f"Valid rows: {stats['valid_records']}\n"
        f"Invalid rows: {stats['invalid_records']}\n"
        f"Duplicate rows excluded: {stats['duplicate_count']}\n"
        f"Successful predictions: {stats['successful_records']}\n"
        f"Failed predictions: {stats['failed_records']}\n"
        f"Predicted Churn: {stats['predicted_churn_count']}\n"
        f"Predicted No Churn: {stats['predicted_no_churn_count']}\n"
        f"Risk distribution - Low: {stats['low_risk_count']}, "
        f"Medium: {stats['medium_risk_count']}, High: {stats['high_risk_count']}\n"
    )


def build_manager_summary_prompt(dashboard: dict[str, Any]) -> str:
    risk = dashboard.get("risk_distribution", {})
    uploads = dashboard.get("upload_summary", {})
    selected_model = dashboard.get("selected_model")
    model_line = (
        f"{selected_model['model_name']} v{selected_model['model_version']} "
        f"(offline recall {selected_model['offline_recall'] * 100:.2f}%, "
        f"ROC-AUC {selected_model['offline_roc_auc'] * 100:.2f}%)"
        if isinstance(selected_model, dict)
        else "None recorded"
    )
    return (
        "Write a concise executive briefing (4 to 6 sentences) using only the "
        "aggregate statistics below. Clearly note that offline model evaluation "
        "metrics differ from live predicted churn rates and that risk thresholds "
        "remain pending business approval.\n\n"
        f"Total customers: {dashboard.get('total_customers', 0)}\n"
        f"Total predictions: {dashboard.get('total_predictions', 0)}\n"
        f"Predicted Churn: {dashboard.get('churn_count', 0)}\n"
        f"Predicted No Churn: {dashboard.get('no_churn_count', 0)}\n"
        f"Churn percentage: {dashboard.get('churn_percentage', 0)}%\n"
        f"Risk distribution - Low: {risk.get('Low', 0)}, "
        f"Medium: {risk.get('Medium', 0)}, High: {risk.get('High', 0)}\n"
        f"Uploads total: {uploads.get('total_uploads', 0)} "
        f"(completed: {uploads.get('completed_uploads', 0)}, "
        f"partial: {uploads.get('partial_success_uploads', 0)}, "
        f"failed: {uploads.get('failed_uploads', 0)})\n"
        f"Selected model: {model_line}\n"
    )
