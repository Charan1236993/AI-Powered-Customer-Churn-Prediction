"""Model loading, risk classification, and single/batch prediction helpers.

Aligned with FRD V1.2 (FR-005, FR-007, FR-008) and TDD V1.4 (Sections 8.3, 8.7, 10.3).
Risk thresholds are configurable via environment variables and explicitly flagged
as pending formal Business Sponsor approval.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from database.models import RiskCategory, map_prediction_label
from ml.explainability import explain_predictions, explain_single_prediction
from ml.preprocess import INT_TO_TARGET, extract_features, prepare_single_record

ML_DIR = Path(__file__).resolve().parent
SOURCE_ROOT = ML_DIR.parent
DEFAULT_MODEL_PATH = SOURCE_ROOT / "saved_models" / "churn_model_bundle.joblib"

# Configurable development defaults ONLY — NOT stakeholder-approved thresholds.
DEFAULT_RISK_THRESHOLD_LOW = 0.33
DEFAULT_RISK_THRESHOLD_HIGH = 0.66
RISK_THRESHOLDS_STATUS = "Pending Business Approval"


class ModelLoadError(RuntimeError):
    """Raised when the trained model bundle cannot be loaded."""


def get_risk_thresholds() -> tuple[float, float]:
    """Load configurable Low/Medium/High churn probability cutoffs from env."""
    raw_low = os.getenv("RISK_THRESHOLD_LOW", str(DEFAULT_RISK_THRESHOLD_LOW))
    raw_high = os.getenv("RISK_THRESHOLD_HIGH", str(DEFAULT_RISK_THRESHOLD_HIGH))
    try:
        low = float(raw_low)
        high = float(raw_high)
    except ValueError as exc:
        raise ValueError("RISK_THRESHOLD_LOW and RISK_THRESHOLD_HIGH must be numeric.") from exc
    if not (0.0 < low < high < 1.0):
        raise ValueError("Risk thresholds must satisfy 0 < RISK_THRESHOLD_LOW < RISK_THRESHOLD_HIGH < 1.")
    return low, high


def classify_risk(churn_probability: float) -> RiskCategory:
    """Map a churn probability in [0, 1] to Low, Medium, or High risk category."""
    if not (0.0 <= churn_probability <= 1.0):
        raise ValueError(f"Churn probability must be within [0, 1]; got {churn_probability}")
    low, high = get_risk_thresholds()
    if churn_probability < low:
        return RiskCategory.LOW
    if churn_probability < high:
        return RiskCategory.MEDIUM
    return RiskCategory.HIGH


def get_model_path(model_path: Path | str | None = None) -> Path:
    if model_path is not None:
        return Path(model_path)
    env_path = os.getenv("CHURN_MODEL_PATH")
    if env_path and env_path.strip():
        return Path(env_path.strip())
    return DEFAULT_MODEL_PATH


def load_model_bundle(model_path: Path | str | None = None) -> dict[str, Any]:
    """Load the saved Joblib model bundle containing model, preprocessor, and metadata."""
    path = get_model_path(model_path)
    if not path.exists():
        raise ModelLoadError(f"Saved model bundle not found at {path}.")
    try:
        bundle = joblib.load(path)
    except Exception as exc:
        raise ModelLoadError(f"Failed to load model bundle from {path}.") from exc

    required_keys = {"model", "preprocessor", "feature_names", "model_name", "model_version"}
    missing = required_keys - set(bundle.keys())
    if missing:
        raise ModelLoadError(f"Saved model bundle is missing required keys: {sorted(missing)}")
    return bundle


def predict_dataframe(
    features_df: pd.DataFrame,
    *,
    include_explanation: bool = True,
    top_k: int = 5,
    bundle: dict[str, Any] | None = None,
    model_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Generate churn predictions, probabilities, risk categories, and optional SHAP explanations."""
    loaded = bundle if bundle is not None else load_model_bundle(model_path)
    clean_features = extract_features(features_df)
    X_transformed = loaded["preprocessor"].transform(clean_features)

    model = loaded["model"]
    probabilities = np.clip(model.predict_proba(X_transformed)[:, 1].astype(float), 0.0, 1.0)
    predicted_ints = model.predict(X_transformed).astype(int)

    explanations: list[dict[str, Any] | None]
    if include_explanation:
        explanations = explain_predictions(
            model=model,
            X_transformed=X_transformed,
            raw_features_df=clean_features,
            feature_names=loaded["feature_names"],
            background_sample=loaded.get("background_sample"),
            top_k=top_k,
        )
    else:
        explanations = [None] * len(clean_features)

    low_th, high_th = get_risk_thresholds()
    results: list[dict[str, Any]] = []
    for idx in range(len(clean_features)):
        prob = float(probabilities[idx])
        internal_class = INT_TO_TARGET[int(predicted_ints[idx])]
        results.append(
            {
                "predicted_class": internal_class,
                "predicted_label": map_prediction_label(internal_class),
                "churn_probability": round(prob, 6),
                "risk_category": classify_risk(prob).value,
                "risk_thresholds": {
                    "low_upper_bound": low_th,
                    "high_lower_bound": high_th,
                    "status": RISK_THRESHOLDS_STATUS,
                },
                "explanation": explanations[idx],
                "model_name": loaded["model_name"],
                "model_version": loaded["model_version"],
            }
        )
    return results


def predict_single(
    customer_data: dict[str, Any],
    *,
    include_explanation: bool = True,
    top_k: int = 5,
    bundle: dict[str, Any] | None = None,
    model_path: Path | str | None = None,
) -> dict[str, Any]:
    """Validate and predict churn for a single customer record."""
    loaded = bundle if bundle is not None else load_model_bundle(model_path)
    features_df, customer_reference = prepare_single_record(customer_data)

    X_transformed = loaded["preprocessor"].transform(features_df)
    model = loaded["model"]
    prob = float(np.clip(model.predict_proba(X_transformed)[0, 1], 0.0, 1.0))
    pred_int = int(model.predict(X_transformed)[0])
    internal_class = INT_TO_TARGET[pred_int]

    explanation = None
    if include_explanation:
        explanation = explain_single_prediction(
            model=model,
            X_transformed=X_transformed,
            raw_features_df=features_df,
            feature_names=loaded["feature_names"],
            background_sample=loaded.get("background_sample"),
            top_k=top_k,
        )

    low_th, high_th = get_risk_thresholds()
    return {
        "customer_reference": customer_reference,
        "predicted_class": internal_class,
        "predicted_label": map_prediction_label(internal_class),
        "churn_probability": round(prob, 6),
        "risk_category": classify_risk(prob).value,
        "risk_thresholds": {
            "low_upper_bound": low_th,
            "high_lower_bound": high_th,
            "status": RISK_THRESHOLDS_STATUS,
        },
        "explanation": explanation,
        "model_name": loaded["model_name"],
        "model_version": loaded["model_version"],
    }
