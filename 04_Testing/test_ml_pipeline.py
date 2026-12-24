"""Automated tests for ML preprocessing, training, evaluation, prediction, and SHAP."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from database.db_connection import get_connection
from ml.explainability import NON_CAUSAL_DISCLAIMER, explain_single_prediction
from ml.predict import (
    RISK_THRESHOLDS_STATUS,
    ModelLoadError,
    classify_risk,
    load_model_bundle,
    predict_single,
)
from ml.preprocess import (
    FEATURE_COLUMNS,
    DatasetValidationError,
    build_preprocessor,
    extract_features,
    load_raw_dataset,
    map_and_clean_dataset,
    prepare_single_record,
    split_train_test,
)
from ml.train_model import (
    DEFAULT_DATASET_PATH,
    DEFAULT_MODEL_OUTPUT_PATH,
    select_best_model,
)

SAMPLE_CUSTOMER_INTERNAL = {
    "customer_reference": "TEST-CUST-001",
    "gender": "Female",
    "senior_citizen": 0,
    "partner": "No",
    "dependents": "No",
    "tenure": 2,
    "phone_service": "Yes",
    "multiple_lines": "No",
    "internet_service": "Fiber optic",
    "online_security": "No",
    "online_backup": "No",
    "device_protection": "No",
    "tech_support": "No",
    "streaming_tv": "Yes",
    "streaming_movies": "No",
    "contract": "Month-to-month",
    "paperless_billing": "Yes",
    "payment_method": "Electronic check",
    "monthly_charges": 85.5,
    "total_charges": 171.0,
}


def test_real_dataset_profile_and_blank_total_charges_handling() -> None:
    raw_df = load_raw_dataset(DEFAULT_DATASET_PATH)
    assert raw_df.shape == (7043, 21)

    cleaned_df, summary = map_and_clean_dataset(
        raw_df,
        require_target=True,
        require_identifier=True,
        allow_blank_total_charges_for_zero_tenure=True,
    )
    assert summary["row_count"] == 7043
    assert summary["duplicate_customer_references"] == 0
    assert summary["coerced_blank_total_charges_zero_tenure"] == 11
    assert cleaned_df["total_charges"].isna().sum() == 0

    features_df = extract_features(cleaned_df)
    assert list(features_df.columns) == FEATURE_COLUMNS
    assert len(FEATURE_COLUMNS) == 19
    assert "customer_reference" not in features_df.columns
    assert "customerID" not in features_df.columns
    assert "churn" not in features_df.columns
    assert "Churn" not in features_df.columns


def test_blank_total_charges_rejected_when_tenure_positive() -> None:
    bad_record = dict(SAMPLE_CUSTOMER_INTERNAL)
    bad_record["tenure"] = 5
    bad_record["total_charges"] = "   "
    with pytest.raises(DatasetValidationError, match="tenure > 0"):
        prepare_single_record(bad_record)

    # Zero tenure with blank total_charges is explicitly mapped to 0.0
    zero_tenure = dict(SAMPLE_CUSTOMER_INTERNAL)
    zero_tenure["tenure"] = 0
    zero_tenure["total_charges"] = " "
    features, ref = prepare_single_record(zero_tenure)
    assert ref == "TEST-CUST-001"
    assert float(features["total_charges"].iloc[0]) == 0.0


def test_validation_rejects_bad_schema_and_values() -> None:
    missing = dict(SAMPLE_CUSTOMER_INTERNAL)
    missing.pop("contract")
    with pytest.raises(DatasetValidationError, match="Missing required columns"):
        prepare_single_record(missing)

    bad_cat = dict(SAMPLE_CUSTOMER_INTERNAL, contract="Lifetime")
    with pytest.raises(DatasetValidationError, match="Unsupported values"):
        prepare_single_record(bad_cat)

    bad_charge = dict(SAMPLE_CUSTOMER_INTERNAL, monthly_charges=-10.0)
    with pytest.raises(DatasetValidationError, match="monthly_charges"):
        prepare_single_record(bad_charge)

    bad_senior = dict(SAMPLE_CUSTOMER_INTERNAL, senior_citizen=2)
    with pytest.raises(DatasetValidationError, match="senior_citizen"):
        prepare_single_record(bad_senior)


def test_stratified_split_is_reproducible() -> None:
    raw_df = load_raw_dataset(DEFAULT_DATASET_PATH)
    cleaned_df, _ = map_and_clean_dataset(raw_df, require_target=True, require_identifier=True)
    X_train_1, X_test_1, y_train_1, y_test_1 = split_train_test(
        cleaned_df, test_size=0.2, random_state=42
    )
    X_train_2, X_test_2, y_train_2, y_test_2 = split_train_test(
        cleaned_df, test_size=0.2, random_state=42
    )
    assert len(X_train_1) == 5634
    assert len(X_test_1) == 1409
    assert X_train_1.index.equals(X_train_2.index)
    assert X_test_1.index.equals(X_test_2.index)
    # Stratification preserves target proportion closely
    assert abs(y_train_1.mean() - y_test_1.mean()) < 0.002


def test_select_best_model_prioritizes_recall_then_f1_then_roc_auc() -> None:
    metrics = {
        "A": {"recall": 0.55, "f1_score": 0.60, "roc_auc": 0.85},
        "B": {"recall": 0.58, "f1_score": 0.59, "roc_auc": 0.82},
        "C": {"recall": 0.58, "f1_score": 0.61, "roc_auc": 0.81},
    }
    assert select_best_model(metrics) == "C"


def test_saved_bundle_and_db_metrics_integrity() -> None:
    bundle = load_model_bundle(DEFAULT_MODEL_OUTPUT_PATH)
    assert set(bundle["all_model_metrics"].keys()) == {
        "LogisticRegression",
        "RandomForest",
        "XGBoost",
    }
    assert bundle["model_name"] == select_best_model(bundle["all_model_metrics"])
    assert bundle["ml_acceptance_thresholds_status"] == "Pending Business Approval"
    assert len(bundle["background_sample"]) > 0

    conn = get_connection(SOURCE_ROOT / "database" / "churn_prediction.db")
    try:
        rows = conn.execute("SELECT * FROM model_metrics").fetchall()
        assert len(rows) == 3
        selected = [r for r in rows if r["is_selected"] == 1]
        assert len(selected) == 1
        assert selected[0]["model_name"] == bundle["model_name"]
        cm = json.loads(selected[0]["confusion_matrix"])
        assert np.asarray(cm).shape == (2, 2)
    finally:
        conn.close()


def test_predict_single_and_shap_explanation() -> None:
    bundle = load_model_bundle(DEFAULT_MODEL_OUTPUT_PATH)
    result = predict_single(SAMPLE_CUSTOMER_INTERNAL, include_explanation=True, top_k=5, bundle=bundle)

    assert result["customer_reference"] == "TEST-CUST-001"
    assert result["predicted_class"] in {"Yes", "No"}
    assert result["predicted_label"] == ("Churn" if result["predicted_class"] == "Yes" else "No Churn")
    assert 0.0 <= result["churn_probability"] <= 1.0
    assert result["risk_category"] in {"Low", "Medium", "High"}
    assert result["risk_thresholds"]["status"] == RISK_THRESHOLDS_STATUS

    explanation = result["explanation"]
    assert explanation is not None
    assert explanation["disclaimer"] == NON_CAUSAL_DISCLAIMER
    factors = explanation["factors"]
    assert len(factors) == 5
    # Sorted descending by absolute SHAP value
    abs_vals = [abs(f["shap_value"]) for f in factors]
    assert abs_vals == sorted(abs_vals, reverse=True)
    for f in factors:
        assert f["direction"] in {"increases_churn_risk", "decreases_churn_risk", "neutral"}

    # Changing customer_reference or adding accidental Churn label MUST NOT alter prediction
    variant = dict(SAMPLE_CUSTOMER_INTERNAL, customer_reference="OTHER-REF-999", Churn="No")
    res_variant = predict_single(variant, include_explanation=False, bundle=bundle)
    assert res_variant["churn_probability"] == result["churn_probability"]
    assert res_variant["predicted_class"] == result["predicted_class"]


def test_predict_single_accepts_ibm_camel_case_headers() -> None:
    camel_record = {
        "customerID": "7590-VHVEG",
        "gender": "Female",
        "SeniorCitizen": 0,
        "Partner": "Yes",
        "Dependents": "No",
        "tenure": 1,
        "PhoneService": "No",
        "MultipleLines": "No phone service",
        "InternetService": "DSL",
        "OnlineSecurity": "No",
        "OnlineBackup": "Yes",
        "DeviceProtection": "No",
        "TechSupport": "No",
        "StreamingTV": "No",
        "StreamingMovies": "No",
        "Contract": "Month-to-month",
        "PaperlessBilling": "Yes",
        "PaymentMethod": "Electronic check",
        "MonthlyCharges": 29.85,
        "TotalCharges": 29.85,
    }
    res = predict_single(camel_record, include_explanation=False)
    assert res["customer_reference"] == "7590-VHVEG"
    assert res["predicted_label"] in {"Churn", "No Churn"}


def test_missing_model_and_risk_threshold_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ModelLoadError):
        load_model_bundle(tmp_path / "does_not_exist.joblib")

    monkeypatch.setenv("RISK_THRESHOLD_LOW", "0.25")
    monkeypatch.setenv("RISK_THRESHOLD_HIGH", "0.75")
    assert classify_risk(0.20).value == "Low"
    assert classify_risk(0.50).value == "Medium"
    assert classify_risk(0.80).value == "High"

    monkeypatch.setenv("RISK_THRESHOLD_LOW", "0.80")
    monkeypatch.setenv("RISK_THRESHOLD_HIGH", "0.30")
    with pytest.raises(ValueError):
        classify_risk(0.50)


def test_shap_tree_explainer_compatibility_rf_and_xgb() -> None:
    raw_df = load_raw_dataset(DEFAULT_DATASET_PATH).iloc[:300].copy()
    cleaned_df, _ = map_and_clean_dataset(raw_df, require_target=True, require_identifier=True)
    X_raw = extract_features(cleaned_df)
    y = (cleaned_df["churn"] == "Yes").astype(int).to_numpy()

    preprocessor = build_preprocessor()
    X_tr = preprocessor.fit_transform(X_raw)
    feature_names = [str(n) for n in preprocessor.get_feature_names_out()]

    for estimator in (
        RandomForestClassifier(n_estimators=10, random_state=42),
        XGBClassifier(n_estimators=10, max_depth=3, eval_metric="logloss", random_state=42),
    ):
        estimator.fit(X_tr, y)
        exp = explain_single_prediction(
            model=estimator,
            X_transformed=X_tr[:1],
            raw_features_df=X_raw.iloc[:1],
            feature_names=feature_names,
            top_k=3,
        )
        assert len(exp["factors"]) == 3
        assert exp["disclaimer"] == NON_CAUSAL_DISCLAIMER
