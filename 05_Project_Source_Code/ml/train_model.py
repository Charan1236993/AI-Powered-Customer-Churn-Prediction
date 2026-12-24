"""Train, evaluate, compare, and persist churn prediction models.

Aligned with TDD V1.4 (Sections 8.4-8.7):
- Uses an 80/20 stratified split with fixed random seed (42).
- Fits preprocessing strictly on training data.
- Compares Logistic Regression, Random Forest, and XGBoost.
- Evaluates Accuracy, Precision, Recall, F1-score, ROC-AUC, and confusion matrix.
- Ranks candidates with primary emphasis on Recall (then F1-score, then ROC-AUC).
- Does NOT invent stakeholder-approved business acceptance thresholds.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from xgboost import XGBClassifier

ML_DIR = Path(__file__).resolve().parent
SOURCE_ROOT = ML_DIR.parent
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from database.db_connection import get_connection, init_db, transaction, utc_now_iso
from ml.preprocess import (
    FEATURE_COLUMNS,
    build_preprocessor,
    load_raw_dataset,
    map_and_clean_dataset,
    split_train_test,
)

DEFAULT_DATASET_PATH = SOURCE_ROOT / "data" / "Telco-Customer-Churn.csv"
DEFAULT_MODEL_OUTPUT_PATH = SOURCE_ROOT / "saved_models" / "churn_model_bundle.joblib"
MODEL_VERSION = "1.0.0"
RANDOM_STATE = 42
TEST_SIZE = 0.2
EVALUATION_DATASET_LABEL = "IBM Telco Customer Churn (Telco-Customer-Churn.csv, 7043 rows)"
EVALUATION_METHOD_LABEL = "80/20 stratified train/test split (random_state=42)"
ML_ACCEPTANCE_THRESHOLDS_STATUS = "Pending Business Approval"
SELECTION_CRITERION = (
    "Highest Recall with F1-score and ROC-AUC as tie-breakers "
    "(no formal business acceptance thresholds approved yet)"
)


def _build_candidate_models(random_state: int = RANDOM_STATE) -> dict[str, Any]:
    return {
        "LogisticRegression": LogisticRegression(
            max_iter=1000,
            random_state=random_state,
        ),
        "RandomForest": RandomForestClassifier(
            n_estimators=300,
            random_state=random_state,
            n_jobs=-1,
        ),
        "XGBoost": XGBClassifier(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=4,
            subsample=0.8,
            colsample_bytree=0.8,
            eval_metric="logloss",
            random_state=random_state,
        ),
    }


def evaluate_model(model: Any, X_test: np.ndarray, y_test: np.ndarray) -> dict[str, Any]:
    """Compute standard binary classification metrics on the held-out test set."""
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]
    cm = confusion_matrix(y_test, y_pred, labels=[0, 1])

    return {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 6),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 6),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 6),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 6),
        "roc_auc": round(float(roc_auc_score(y_test, y_proba)), 6),
        "confusion_matrix": cm.tolist(),
    }


def select_best_model(comparison: dict[str, dict[str, Any]]) -> str:
    """Select candidate emphasizing Recall, then F1-score, then ROC-AUC."""
    return max(
        comparison.keys(),
        key=lambda name: (
            comparison[name]["recall"],
            comparison[name]["f1_score"],
            comparison[name]["roc_auc"],
        ),
    )


def save_metrics_to_db(
    *,
    comparison: dict[str, dict[str, Any]],
    selected_model_name: str,
    model_version: str = MODEL_VERSION,
    evaluation_dataset: str = EVALUATION_DATASET_LABEL,
    evaluation_method: str = EVALUATION_METHOD_LABEL,
    evaluation_date: str | None = None,
    db_path: Path | str | None = None,
) -> None:
    """Persist all candidate evaluation metrics in SQLite ``model_metrics`` table."""
    eval_ts = utc_now_iso() if evaluation_date is None else evaluation_date
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        with transaction(conn, immediate=True):
            # Clear prior selection flag so the single-selected unique index stays valid.
            conn.execute("UPDATE model_metrics SET is_selected = 0 WHERE is_selected = 1")
            for model_name, metrics in comparison.items():
                is_selected = 1 if model_name == selected_model_name else 0
                conn.execute(
                    """
                    INSERT INTO model_metrics (
                        model_name, model_version, accuracy, precision, recall,
                        f1_score, roc_auc, confusion_matrix, evaluation_dataset,
                        evaluation_method, evaluation_date, is_selected
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        model_name,
                        model_version,
                        metrics["accuracy"],
                        metrics["precision"],
                        metrics["recall"],
                        metrics["f1_score"],
                        metrics["roc_auc"],
                        json.dumps(metrics["confusion_matrix"]),
                        evaluation_dataset,
                        evaluation_method,
                        eval_ts,
                        is_selected,
                    ),
                )
    finally:
        conn.close()


def train_and_save(
    *,
    dataset_path: Path | str = DEFAULT_DATASET_PATH,
    model_output_path: Path | str = DEFAULT_MODEL_OUTPUT_PATH,
    model_version: str = MODEL_VERSION,
    random_state: int = RANDOM_STATE,
    test_size: float = TEST_SIZE,
    save_to_db: bool = True,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Run full training, evaluation, comparison, selection, and Joblib persistence."""
    raw_df = load_raw_dataset(dataset_path)
    cleaned_df, prep_summary = map_and_clean_dataset(
        raw_df,
        require_target=True,
        require_identifier=True,
        allow_blank_total_charges_for_zero_tenure=True,
    )

    X_train_raw, X_test_raw, y_train, y_test = split_train_test(
        cleaned_df,
        test_size=test_size,
        random_state=random_state,
    )

    # Fit preprocessing strictly on training split to prevent data leakage.
    preprocessor = build_preprocessor()
    X_train = preprocessor.fit_transform(X_train_raw)
    X_test = preprocessor.transform(X_test_raw)
    feature_names = [str(name) for name in preprocessor.get_feature_names_out()]

    y_train_arr = y_train.to_numpy()
    y_test_arr = y_test.to_numpy()

    candidates = _build_candidate_models(random_state=random_state)
    fitted_models: dict[str, Any] = {}
    comparison: dict[str, dict[str, Any]] = {}

    for name, estimator in candidates.items():
        estimator.fit(X_train, y_train_arr)
        fitted_models[name] = estimator
        comparison[name] = evaluate_model(estimator, X_test, y_test_arr)

    selected_name = select_best_model(comparison)
    selected_model = fitted_models[selected_name]
    eval_date = utc_now_iso()

    # Keep a small seeded training background sample for SHAP LinearExplainer compatibility.
    rng = np.random.default_rng(random_state)
    bg_size = min(200, X_train.shape[0])
    bg_indices = rng.choice(X_train.shape[0], size=bg_size, replace=False)
    background_sample = X_train[bg_indices].copy()

    bundle: dict[str, Any] = {
        "model": selected_model,
        "preprocessor": preprocessor,
        "feature_names": feature_names,
        "raw_feature_columns": list(FEATURE_COLUMNS),
        "model_name": selected_name,
        "model_version": model_version,
        "random_state": random_state,
        "test_size": test_size,
        "train_rows": int(X_train.shape[0]),
        "test_rows": int(X_test.shape[0]),
        "preprocessing_summary": prep_summary,
        "metrics": comparison[selected_name],
        "all_model_metrics": comparison,
        "background_sample": background_sample,
        "evaluation_dataset": EVALUATION_DATASET_LABEL,
        "evaluation_method": EVALUATION_METHOD_LABEL,
        "evaluation_date": eval_date,
        "selection_criterion": SELECTION_CRITERION,
        "ml_acceptance_thresholds_status": ML_ACCEPTANCE_THRESHOLDS_STATUS,
    }

    output_path = Path(model_output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, output_path)

    if save_to_db:
        save_metrics_to_db(
            comparison=comparison,
            selected_model_name=selected_name,
            model_version=model_version,
            evaluation_dataset=EVALUATION_DATASET_LABEL,
            evaluation_method=EVALUATION_METHOD_LABEL,
            evaluation_date=eval_date,
            db_path=db_path,
        )

    return {
        "model_output_path": str(output_path),
        "selected_model": selected_name,
        "model_version": model_version,
        "train_rows": int(X_train.shape[0]),
        "test_rows": int(X_test.shape[0]),
        "preprocessing_summary": prep_summary,
        "comparison": comparison,
        "selection_criterion": SELECTION_CRITERION,
        "ml_acceptance_thresholds_status": ML_ACCEPTANCE_THRESHOLDS_STATUS,
        "evaluation_date": eval_date,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train and compare Telco churn ML models.")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET_PATH))
    parser.add_argument("--output", default=str(DEFAULT_MODEL_OUTPUT_PATH))
    parser.add_argument("--version", default=MODEL_VERSION)
    parser.add_argument("--no-db", action="store_true", help="Skip saving metrics to SQLite.")
    args = parser.parse_args(argv)

    result = train_and_save(
        dataset_path=args.dataset,
        model_output_path=args.output,
        model_version=args.version,
        save_to_db=not args.no_db,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
