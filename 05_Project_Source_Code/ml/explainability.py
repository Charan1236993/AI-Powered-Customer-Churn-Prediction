"""SHAP prediction explainability helpers.

Aligned with FRD V1.2 (FR-008) and TDD V1.4 (Section 8.8).
Explanations describe features influencing the model's prediction and MUST NOT
be presented as proof of causation.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap

NON_CAUSAL_DISCLAIMER = (
    "These SHAP explanations describe how customer features contributed to the "
    "model's predicted churn score and do not establish proof of causation."
)


def _humanize_encoded_feature(
    encoded_name: str,
    raw_row: pd.Series,
) -> tuple[str, Any]:
    """Map a ColumnTransformer output name back to its source feature and raw value."""
    if encoded_name.startswith("num__"):
        base = encoded_name[len("num__") :]
        return base, float(raw_row[base]) if base in raw_row else None
    if encoded_name.startswith("bin__"):
        base = encoded_name[len("bin__") :]
        return base, int(raw_row[base]) if base in raw_row else None
    if encoded_name.startswith("cat__"):
        remainder = encoded_name[len("cat__") :]
        for col in raw_row.index:
            prefix = f"{col}_"
            if remainder.startswith(prefix):
                category = remainder[len(prefix) :]
                return f"{col} = {category}", str(raw_row[col])
        return remainder, None
    return encoded_name, None


def _build_explainer(model: Any, background_sample: np.ndarray | None) -> Any:
    """Create the appropriate SHAP explainer for the trained model family."""
    module_name = type(model).__module__.lower()
    class_name = type(model).__name__.lower()

    if "linear_model" in module_name or "logisticregression" in class_name:
        if background_sample is None or len(background_sample) == 0:
            raise ValueError("LinearExplainer requires a non-empty background_sample.")
        return shap.LinearExplainer(model, background_sample)

    return shap.TreeExplainer(model)


def _extract_positive_class_shap_values(
    shap_values: Any,
    n_features: int,
) -> np.ndarray:
    """Normalize SHAP output across model families into shape (n_samples, n_features)."""
    # Legacy list-of-arrays format: [class_0_array, class_1_array]
    if isinstance(shap_values, list):
        arr = np.asarray(shap_values[1] if len(shap_values) > 1 else shap_values[0])
    else:
        arr = np.asarray(shap_values)

    if arr.ndim == 3:
        # Shape (n_samples, n_features, n_classes) -> take churn class index 1
        arr = arr[:, :, 1] if arr.shape[2] > 1 else arr[:, :, 0]
    elif arr.ndim == 1:
        arr = arr.reshape(1, -1)

    if arr.shape[1] != n_features:
        raise ValueError(
            f"Unexpected SHAP values shape {arr.shape}; expected {n_features} features."
        )
    return arr


def explain_predictions(
    *,
    model: Any,
    X_transformed: np.ndarray,
    raw_features_df: pd.DataFrame,
    feature_names: list[str],
    background_sample: np.ndarray | None = None,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Compute top-k SHAP contributing factors for one or more transformed records."""
    if top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    explainer = _build_explainer(model, background_sample)
    raw_shap = explainer.shap_values(X_transformed)
    matrix = _extract_positive_class_shap_values(raw_shap, len(feature_names))

    explanations: list[dict[str, Any]] = []
    for row_idx in range(matrix.shape[0]):
        row_values = matrix[row_idx]
        raw_row = raw_features_df.iloc[row_idx]

        order = np.argsort(np.abs(row_values))[::-1][: min(top_k, len(feature_names))]
        factors: list[dict[str, Any]] = []
        for feat_idx in order:
            impact = float(row_values[feat_idx])
            encoded_name = feature_names[int(feat_idx)]
            display_feature, display_value = _humanize_encoded_feature(encoded_name, raw_row)
            direction = (
                "increases_churn_risk"
                if impact > 0
                else ("decreases_churn_risk" if impact < 0 else "neutral")
            )
            factors.append(
                {
                    "feature": display_feature,
                    "encoded_feature": encoded_name,
                    "value": display_value,
                    "shap_value": round(impact, 6),
                    "direction": direction,
                }
            )

        explanations.append(
            {
                "disclaimer": NON_CAUSAL_DISCLAIMER,
                "factors": factors,
            }
        )
    return explanations


def explain_single_prediction(
    *,
    model: Any,
    X_transformed: np.ndarray,
    raw_features_df: pd.DataFrame,
    feature_names: list[str],
    background_sample: np.ndarray | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    """Compute SHAP contributing factors for a single customer prediction."""
    return explain_predictions(
        model=model,
        X_transformed=X_transformed,
        raw_features_df=raw_features_df,
        feature_names=feature_names,
        background_sample=background_sample,
        top_k=top_k,
    )[0]
