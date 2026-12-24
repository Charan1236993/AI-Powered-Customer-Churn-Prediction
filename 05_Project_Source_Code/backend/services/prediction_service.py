"""Prediction persistence, batch processing, history, dashboard, and metrics services.

Aligned with BRD V1.1, FRD V1.2 (FR-005..FR-012), and TDD V1.4 (Sections 6, 9, 10, 11).
Risk thresholds and ML acceptance targets remain marked Pending Business Approval.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from typing import Any

import pandas as pd

from backend.services.upload_service import (
    UploadNotFoundError,
    delete_staged_file,
    get_upload_record,
    load_staged_upload_dataframe,
    validate_uploaded_dataframe,
)
from database.db_connection import transaction, utc_now_iso
from database.models import (
    RiskCategory,
    UploadStatus,
    UserRecord,
    UserRole,
    map_prediction_label,
)
from ml.explainability import NON_CAUSAL_DISCLAIMER
from ml.predict import (
    RISK_THRESHOLDS_STATUS,
    ModelLoadError,
    get_risk_thresholds,
    load_model_bundle,
    predict_dataframe,
    predict_single,
)
from ml.preprocess import (
    FEATURE_COLUMNS,
    IDENTIFIER_COLUMN,
    DatasetValidationError,
    prepare_single_record,
)

FINAL_UPLOAD_STATUSES = frozenset(
    {
        UploadStatus.COMPLETED,
        UploadStatus.PARTIAL_SUCCESS,
        UploadStatus.FAILED,
    }
)


class PredictionServiceError(Exception):
    """Base error for prediction service operations."""


class BatchStateError(PredictionServiceError):
    """Raised when an upload batch cannot be processed in its current state."""


class PredictionInputError(PredictionServiceError):
    """Raised when customer input for single prediction is invalid."""


def _insert_customer_and_prediction(
    conn: sqlite3.Connection,
    *,
    customer_reference: str,
    features: dict[str, Any],
    prediction: dict[str, Any],
    user_id: int,
    batch_id: int | None,
    timestamp: str,
) -> tuple[int, int]:
    """Insert ``customer_data`` and ``prediction_history`` inside current transaction."""
    cust_cur = conn.execute(
        """
        INSERT INTO customer_data (
            customer_reference, gender, senior_citizen, partner, dependents,
            tenure, phone_service, multiple_lines, internet_service,
            online_security, online_backup, device_protection, tech_support,
            streaming_tv, streaming_movies, contract, paperless_billing,
            payment_method, monthly_charges, total_charges, uploaded_by, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            customer_reference,
            features["gender"],
            int(features["senior_citizen"]),
            features["partner"],
            features["dependents"],
            int(features["tenure"]),
            features["phone_service"],
            features["multiple_lines"],
            features["internet_service"],
            features["online_security"],
            features["online_backup"],
            features["device_protection"],
            features["tech_support"],
            features["streaming_tv"],
            features["streaming_movies"],
            features["contract"],
            features["paperless_billing"],
            features["payment_method"],
            float(features["monthly_charges"]),
            float(features["total_charges"]),
            user_id,
            timestamp,
        ),
    )
    customer_id = int(cust_cur.lastrowid)

    explanation_json = json.dumps(prediction["explanation"]) if prediction.get("explanation") is not None else "[]"
    pred_cur = conn.execute(
        """
        INSERT INTO prediction_history (
            customer_id, customer_reference, user_id, predicted_class,
            churn_probability, risk_category, explanation, model_version,
            batch_id, prediction_date
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            customer_id,
            customer_reference,
            user_id,
            prediction["predicted_class"],
            float(prediction["churn_probability"]),
            prediction["risk_category"],
            explanation_json,
            prediction["model_version"],
            batch_id,
            timestamp,
        ),
    )
    prediction_id = int(pred_cur.lastrowid)
    return customer_id, prediction_id


def run_single_prediction(
    conn: sqlite3.Connection,
    *,
    user: UserRecord,
    customer_data: dict[str, Any],
    include_explanation: bool = True,
    top_k: int = 5,
    bundle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate, predict, explain, and persist a single customer prediction."""
    try:
        features_df, customer_reference = prepare_single_record(customer_data)
    except DatasetValidationError as exc:
        raise PredictionInputError(str(exc)) from exc

    if not customer_reference:
        raise PredictionInputError("customer_reference (or customerID) is required.")

    loaded = bundle if bundle is not None else load_model_bundle()
    prediction = predict_single(
        customer_data,
        include_explanation=include_explanation,
        top_k=top_k,
        bundle=loaded,
    )
    features_row = {col: features_df.iloc[0][col] for col in FEATURE_COLUMNS}
    now = utc_now_iso()

    with transaction(conn, immediate=True):
        customer_id, prediction_id = _insert_customer_and_prediction(
            conn,
            customer_reference=customer_reference,
            features=features_row,
            prediction=prediction,
            user_id=user.user_id,
            batch_id=None,
            timestamp=now,
        )

    return {
        "prediction_id": prediction_id,
        "customer_id": customer_id,
        "customer_reference": customer_reference,
        "predicted_class": prediction["predicted_class"],
        "predicted_label": prediction["predicted_label"],
        "churn_probability": prediction["churn_probability"],
        "risk_category": prediction["risk_category"],
        "risk_thresholds": prediction["risk_thresholds"],
        "explanation": prediction["explanation"],
        "model_name": prediction["model_name"],
        "model_version": prediction["model_version"],
        "batch_id": None,
        "prediction_date": now,
    }


def _determine_batch_status(total_records: int, successful_records: int) -> UploadStatus:
    if successful_records == 0:
        return UploadStatus.FAILED
    if successful_records == total_records:
        return UploadStatus.COMPLETED
    return UploadStatus.PARTIAL_SUCCESS


def run_batch_prediction(
    conn: sqlite3.Connection,
    *,
    user: UserRecord,
    upload_id: int,
    include_explanation: bool = True,
    top_k: int = 5,
    bundle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Process a validated staged upload batch and always clean up its temp file."""
    upload = get_upload_record(conn, upload_id)

    # Authorization check: Retention Employees can process only their own uploads.
    if user.role != UserRole.MANAGER and upload.user_id != user.user_id:
        raise PermissionError("You do not have permission to process this upload batch.")

    if upload.upload_status in FINAL_UPLOAD_STATUSES:
        raise BatchStateError("Upload batch has already been processed.")

    if upload.upload_status == UploadStatus.VALIDATION_FAILED or upload.valid_records == 0:
        delete_staged_file(upload.upload_id, upload.file_format)
        raise BatchStateError(
            "Upload contains no valid records eligible for prediction. No predictions were generated."
        )

    loaded: dict[str, Any] | None = None
    successful_records = 0
    processing_errors: list[dict[str, Any]] = []
    prediction_results: list[dict[str, Any]] = []
    validation_summary: dict[str, Any] = {
        "total_records": upload.total_records,
        "valid_records": upload.valid_records,
        "invalid_records": upload.invalid_records,
        "duplicate_references": [],
        "validation_errors": [],
        "duplicate_rule_status": "Pending Business Approval (first occurrence retained)",
    }

    try:
        raw_df = load_staged_upload_dataframe(upload)
        validation_summary = validate_uploaded_dataframe(raw_df)
        valid_rows: list[dict[str, Any]] = validation_summary["valid_rows"]
        valid_row_numbers: list[int] = validation_summary["valid_row_numbers"]

        loaded = bundle if bundle is not None else load_model_bundle()

        # Predict in bulk for performance; fall back per-row if bulk fails.
        batch_preds: list[dict[str, Any] | None]
        if valid_rows:
            features_df = pd.DataFrame(valid_rows)[FEATURE_COLUMNS]
            try:
                batch_preds = list(
                    predict_dataframe(
                        features_df,
                        include_explanation=include_explanation,
                        top_k=top_k,
                        bundle=loaded,
                    )
                )
            except Exception:
                batch_preds = []
                for row_dict in valid_rows:
                    try:
                        batch_preds.append(
                            predict_single(
                                row_dict,
                                include_explanation=include_explanation,
                                top_k=top_k,
                                bundle=loaded,
                            )
                        )
                    except Exception:
                        batch_preds.append(None)
        else:
            batch_preds = []

        now = utc_now_iso()
        total_records = validation_summary["total_records"]
        valid_records = validation_summary["valid_records"]
        invalid_records = validation_summary["invalid_records"]

        # One outer write transaction for the batch with per-row SAVEPOINT isolation.
        # Preserves partial-batch error handling and full SQLite durability (no WAL/sync changes)
        # while avoiding one synchronous disk commit per row.
        with transaction(conn, immediate=True):
            for row_num, row_dict, pred in zip(valid_row_numbers, valid_rows, batch_preds):
                customer_ref = row_dict[IDENTIFIER_COLUMN]
                if pred is None:
                    processing_errors.append(
                        {
                            "row_number": row_num,
                            "customer_reference": customer_ref,
                            "error_type": "prediction_error",
                            "errors": ["Prediction generation failed for this record."],
                        }
                    )
                    continue

                savepoint_name = f"sp_row_{int(row_num)}"
                conn.execute(f"SAVEPOINT {savepoint_name}")
                try:
                    customer_id, prediction_id = _insert_customer_and_prediction(
                        conn,
                        customer_reference=customer_ref,
                        features=row_dict,
                        prediction=pred,
                        user_id=user.user_id,
                        batch_id=upload.upload_id,
                        timestamp=now,
                    )
                except sqlite3.Error:
                    if not conn.in_transaction:
                        raise
                    conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint_name}")
                    conn.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                    processing_errors.append(
                        {
                            "row_number": row_num,
                            "customer_reference": customer_ref,
                            "error_type": "storage_error",
                            "errors": ["Prediction result could not be saved."],
                        }
                    )
                    continue

                conn.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                successful_records += 1
                prediction_results.append(
                    {
                        "prediction_id": prediction_id,
                        "customer_id": customer_id,
                        "customer_reference": customer_ref,
                        "predicted_class": pred["predicted_class"],
                        "predicted_label": pred["predicted_label"],
                        "churn_probability": pred["churn_probability"],
                        "risk_category": pred["risk_category"],
                        "risk_thresholds": pred["risk_thresholds"],
                        "explanation": pred["explanation"],
                        "model_name": pred["model_name"],
                        "model_version": pred["model_version"],
                        "batch_id": upload.upload_id,
                        "prediction_date": now,
                    }
                )

            failed_records = total_records - successful_records
            final_status = _determine_batch_status(total_records, successful_records)

            conn.execute(
                """
                UPDATE upload_history
                SET total_records = ?,
                    valid_records = ?,
                    invalid_records = ?,
                    successful_records = ?,
                    failed_records = ?,
                    upload_status = ?
                WHERE upload_id = ?
                """,
                (
                    total_records,
                    valid_records,
                    invalid_records,
                    successful_records,
                    failed_records,
                    final_status.value,
                    upload.upload_id,
                ),
            )

        return {
            "upload_id": upload.upload_id,
            "file_name": upload.file_name,
            "upload_status": final_status.value,
            "total_records": total_records,
            "valid_records": valid_records,
            "invalid_records": invalid_records,
            "duplicate_count": len(validation_summary["duplicate_references"]),
            "duplicate_references": validation_summary["duplicate_references"],
            "duplicate_rule_status": validation_summary["duplicate_rule_status"],
            "successful_records": successful_records,
            "failed_records": failed_records,
            "validation_errors": validation_summary["validation_errors"],
            "processing_errors": processing_errors,
            "predictions": prediction_results,
        }
    except UploadNotFoundError:
        raise
    except ModelLoadError:
        with transaction(conn, immediate=True):
            conn.execute(
                """
                UPDATE upload_history
                SET successful_records = 0,
                    failed_records = ?,
                    upload_status = ?
                WHERE upload_id = ?
                """,
                (upload.total_records, UploadStatus.FAILED.value, upload.upload_id),
            )
        raise
    except Exception:
        # Outer transaction rolled back (nothing committed), so record FAILED with 0 saved rows.
        try:
            with transaction(conn, immediate=True):
                conn.execute(
                    """
                    UPDATE upload_history
                    SET successful_records = 0,
                        failed_records = ?,
                        upload_status = ?
                    WHERE upload_id = ?
                    """,
                    (upload.total_records, UploadStatus.FAILED.value, upload.upload_id),
                )
        except sqlite3.Error:
            pass
        raise
    finally:
        # Always remove the temporary staged file regardless of outcome.
        delete_staged_file(upload.upload_id, upload.file_format)


def list_prediction_history(
    conn: sqlite3.Connection,
    *,
    user: UserRecord,
    customer_reference: str | None = None,
    risk_category: RiskCategory | None = None,
    batch_id: int | None = None,
    filter_user_id: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Retrieve authorized prediction history with strict backend ownership enforcement."""
    clauses: list[str] = []
    params: list[Any] = []

    if user.role == UserRole.RETENTION_EMPLOYEE:
        if filter_user_id is not None and filter_user_id != user.user_id:
            raise PermissionError("You do not have permission to view another employee's prediction history.")
        clauses.append("p.user_id = ?")
        params.append(user.user_id)
    elif filter_user_id is not None:
        clauses.append("p.user_id = ?")
        params.append(filter_user_id)

    if customer_reference and customer_reference.strip():
        clauses.append("p.customer_reference = ?")
        params.append(customer_reference.strip())
    if risk_category is not None:
        clauses.append("p.risk_category = ?")
        params.append(risk_category.value)
    if batch_id is not None:
        clauses.append("p.batch_id = ?")
        params.append(batch_id)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    total_row = conn.execute(
        f"SELECT COUNT(*) AS cnt FROM prediction_history p {where_sql}",
        params,
    ).fetchone()
    total = int(total_row["cnt"])

    rows = conn.execute(
        f"""
        SELECT
            p.prediction_id,
            p.customer_id,
            p.customer_reference,
            p.user_id,
            u.full_name AS user_full_name,
            p.predicted_class,
            p.churn_probability,
            p.risk_category,
            p.explanation,
            p.model_version,
            p.batch_id,
            p.prediction_date
        FROM prediction_history p
        JOIN users u ON u.user_id = p.user_id
        {where_sql}
        ORDER BY p.prediction_date DESC, p.prediction_id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()

    items: list[dict[str, Any]] = []
    for row in rows:
        try:
            explanation_obj = json.loads(row["explanation"])
        except (TypeError, ValueError):
            explanation_obj = []
        internal_cls = str(row["predicted_class"])
        items.append(
            {
                "prediction_id": int(row["prediction_id"]),
                "customer_id": int(row["customer_id"]),
                "customer_reference": str(row["customer_reference"]),
                "user_id": int(row["user_id"]),
                "user_full_name": str(row["user_full_name"]),
                "predicted_class": internal_cls,
                "predicted_label": map_prediction_label(internal_cls),
                "churn_probability": float(row["churn_probability"]),
                "risk_category": str(row["risk_category"]),
                "explanation": explanation_obj,
                "model_version": str(row["model_version"]),
                "batch_id": row["batch_id"],
                "prediction_date": str(row["prediction_date"]),
            }
        )

    return {
        "predictions": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def _grouped_churn_breakdown(conn: sqlite3.Connection, group_expr: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        f"""
        SELECT
            {group_expr} AS category,
            COUNT(*) AS total,
            SUM(CASE WHEN p.predicted_class = 'Yes' THEN 1 ELSE 0 END) AS churn_count,
            SUM(CASE WHEN p.predicted_class = 'No' THEN 1 ELSE 0 END) AS no_churn_count
        FROM prediction_history p
        JOIN customer_data c ON c.customer_id = p.customer_id
        GROUP BY category
        ORDER BY total DESC, category ASC
        """
    ).fetchall()
    output: list[dict[str, Any]] = []
    for row in rows:
        total = int(row["total"])
        churn = int(row["churn_count"] or 0)
        no_churn = int(row["no_churn_count"] or 0)
        rate = round(churn / total, 6) if total else 0.0
        output.append(
            {
                "category": str(row["category"]),
                "total": total,
                "churn_count": churn,
                "no_churn_count": no_churn,
                "churn_rate": rate,
                "churn_percentage": round(rate * 100.0, 2),
            }
        )
    return output


def _aggregate_important_factors(conn: sqlite3.Connection, top_n: int = 8) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT explanation FROM prediction_history").fetchall()
    impact_sum: dict[str, float] = defaultdict(float)
    impact_count: dict[str, int] = defaultdict(int)
    signed_sum: dict[str, float] = defaultdict(float)

    for row in rows:
        try:
            payload = json.loads(row["explanation"])
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        factors = payload.get("factors", [])
        if not isinstance(factors, list):
            continue
        for item in factors:
            if not isinstance(item, dict) or "feature" not in item or "shap_value" not in item:
                continue
            fname = str(item["feature"])
            val = float(item["shap_value"])
            impact_sum[fname] += abs(val)
            signed_sum[fname] += val
            impact_count[fname] += 1

    ranked = sorted(impact_sum.items(), key=lambda kv: kv[1] / impact_count[kv[0]], reverse=True)[:top_n]
    return [
        {
            "feature": fname,
            "mean_abs_shap": round(total_abs / impact_count[fname], 6),
            "mean_shap": round(signed_sum[fname] / impact_count[fname], 6),
            "occurrences": impact_count[fname],
        }
        for fname, total_abs in ranked
    ]


def get_dashboard_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    """Build Manager-only dashboard KPIs and embedded FR-010 analytics."""
    total_customers = int(conn.execute("SELECT COUNT(*) AS cnt FROM customer_data").fetchone()["cnt"])
    distinct_customers = int(
        conn.execute("SELECT COUNT(DISTINCT customer_reference) AS cnt FROM customer_data").fetchone()["cnt"]
    )

    counts_row = conn.execute(
        """
        SELECT
            COUNT(*) AS total_predictions,
            SUM(CASE WHEN predicted_class = 'Yes' THEN 1 ELSE 0 END) AS churn_count,
            SUM(CASE WHEN predicted_class = 'No' THEN 1 ELSE 0 END) AS no_churn_count,
            SUM(CASE WHEN risk_category = 'Low' THEN 1 ELSE 0 END) AS low_risk,
            SUM(CASE WHEN risk_category = 'Medium' THEN 1 ELSE 0 END) AS medium_risk,
            SUM(CASE WHEN risk_category = 'High' THEN 1 ELSE 0 END) AS high_risk
        FROM prediction_history
        """
    ).fetchone()

    total_predictions = int(counts_row["total_predictions"])
    churn_count = int(counts_row["churn_count"] or 0)
    no_churn_count = int(counts_row["no_churn_count"] or 0)
    churn_rate = round(churn_count / total_predictions, 6) if total_predictions else 0.0

    risk_distribution = {
        "Low": int(counts_row["low_risk"] or 0),
        "Medium": int(counts_row["medium_risk"] or 0),
        "High": int(counts_row["high_risk"] or 0),
    }

    tenure_case = """
        CASE
            WHEN c.tenure <= 12 THEN '0-12 months'
            WHEN c.tenure <= 24 THEN '13-24 months'
            WHEN c.tenure <= 48 THEN '25-48 months'
            ELSE '49+ months'
        END
    """

    trend_rows = conn.execute(
        """
        SELECT
            substr(prediction_date, 1, 10) AS date,
            COUNT(*) AS total,
            SUM(CASE WHEN predicted_class = 'Yes' THEN 1 ELSE 0 END) AS churn_count,
            SUM(CASE WHEN predicted_class = 'No' THEN 1 ELSE 0 END) AS no_churn_count
        FROM prediction_history
        GROUP BY date
        ORDER BY date ASC
        """
    ).fetchall()
    churn_trends = [
        {
            "date": str(r["date"]),
            "total": int(r["total"]),
            "churn_count": int(r["churn_count"] or 0),
            "no_churn_count": int(r["no_churn_count"] or 0),
            "churn_rate": round(int(r["churn_count"] or 0) / int(r["total"]), 6) if int(r["total"]) else 0.0,
        }
        for r in trend_rows
    ]

    recent_rows = conn.execute(
        """
        SELECT
            prediction_id, customer_id, customer_reference, user_id,
            predicted_class, churn_probability, risk_category,
            model_version, batch_id, prediction_date
        FROM prediction_history
        ORDER BY prediction_date DESC, prediction_id DESC
        LIMIT 10
        """
    ).fetchall()
    recent_predictions = [
        {
            "prediction_id": int(r["prediction_id"]),
            "customer_id": int(r["customer_id"]),
            "customer_reference": str(r["customer_reference"]),
            "user_id": int(r["user_id"]),
            "predicted_class": str(r["predicted_class"]),
            "predicted_label": map_prediction_label(str(r["predicted_class"])),
            "churn_probability": float(r["churn_probability"]),
            "risk_category": str(r["risk_category"]),
            "model_version": str(r["model_version"]),
            "batch_id": r["batch_id"],
            "prediction_date": str(r["prediction_date"]),
        }
        for r in recent_rows
    ]

    upload_row = conn.execute(
        """
        SELECT
            COUNT(*) AS total_uploads,
            SUM(CASE WHEN upload_status = 'COMPLETED' THEN 1 ELSE 0 END) AS completed_uploads,
            SUM(CASE WHEN upload_status = 'PARTIAL_SUCCESS' THEN 1 ELSE 0 END) AS partial_success_uploads,
            SUM(CASE WHEN upload_status = 'FAILED' THEN 1 ELSE 0 END) AS failed_uploads,
            SUM(CASE WHEN upload_status = 'VALIDATION_FAILED' THEN 1 ELSE 0 END) AS validation_failed_uploads
        FROM upload_history
        """
    ).fetchone()

    selected_model_row = conn.execute(
        """
        SELECT model_name, model_version, recall, f1_score, roc_auc, evaluation_date
        FROM model_metrics
        WHERE is_selected = 1
        LIMIT 1
        """
    ).fetchone()
    selected_model = (
        {
            "model_name": str(selected_model_row["model_name"]),
            "model_version": str(selected_model_row["model_version"]),
            "offline_recall": float(selected_model_row["recall"]),
            "offline_f1_score": float(selected_model_row["f1_score"]),
            "offline_roc_auc": float(selected_model_row["roc_auc"]),
            "evaluation_date": str(selected_model_row["evaluation_date"]),
            "note": "Offline evaluation metrics are distinct from live predicted churn rates.",
        }
        if selected_model_row is not None
        else None
    )

    low_th, high_th = get_risk_thresholds()
    return {
        "total_customers": total_customers,
        "total_distinct_customer_references": distinct_customers,
        "total_predictions": total_predictions,
        "churn_count": churn_count,
        "no_churn_count": no_churn_count,
        "churn_rate": churn_rate,
        "churn_percentage": round(churn_rate * 100.0, 2),
        "risk_distribution": risk_distribution,
        "risk_thresholds": {
            "low_upper_bound": low_th,
            "high_lower_bound": high_th,
            "status": RISK_THRESHOLDS_STATUS,
        },
        "analytics": {
            "churn_distribution": {
                "Churn": churn_count,
                "No Churn": no_churn_count,
            },
            "contract_analysis": _grouped_churn_breakdown(conn, "c.contract"),
            "tenure_analysis": _grouped_churn_breakdown(conn, tenure_case),
            "internet_service_analysis": _grouped_churn_breakdown(conn, "c.internet_service"),
            "payment_method_analysis": _grouped_churn_breakdown(conn, "c.payment_method"),
            "important_churn_factors": _aggregate_important_factors(conn),
            "explainability_disclaimer": NON_CAUSAL_DISCLAIMER,
            "churn_trends": churn_trends,
        },
        "recent_predictions": recent_predictions,
        "upload_summary": {
            "total_uploads": int(upload_row["total_uploads"]),
            "completed_uploads": int(upload_row["completed_uploads"] or 0),
            "partial_success_uploads": int(upload_row["partial_success_uploads"] or 0),
            "failed_uploads": int(upload_row["failed_uploads"] or 0),
            "validation_failed_uploads": int(upload_row["validation_failed_uploads"] or 0),
        },
        "selected_model": selected_model,
    }


def get_model_metrics(conn: sqlite3.Connection) -> dict[str, Any]:
    """Retrieve stored model comparison metrics from SQLite (no retraining)."""
    rows = conn.execute(
        """
        SELECT
            metric_id, model_name, model_version, accuracy, precision, recall,
            f1_score, roc_auc, confusion_matrix, evaluation_dataset,
            evaluation_method, evaluation_date, is_selected
        FROM model_metrics
        ORDER BY is_selected DESC, recall DESC, f1_score DESC, roc_auc DESC
        """
    ).fetchall()

    models: list[dict[str, Any]] = []
    selected_model_name: str | None = None
    for row in rows:
        is_selected = bool(row["is_selected"])
        if is_selected:
            selected_model_name = str(row["model_name"])
        try:
            cm = json.loads(row["confusion_matrix"])
        except (TypeError, ValueError):
            cm = row["confusion_matrix"]
        models.append(
            {
                "metric_id": int(row["metric_id"]),
                "model_name": str(row["model_name"]),
                "model_version": str(row["model_version"]),
                "accuracy": float(row["accuracy"]),
                "precision": float(row["precision"]),
                "recall": float(row["recall"]),
                "f1_score": float(row["f1_score"]),
                "roc_auc": float(row["roc_auc"]),
                "confusion_matrix": cm,
                "evaluation_dataset": str(row["evaluation_dataset"]),
                "evaluation_method": str(row["evaluation_method"]),
                "evaluation_date": str(row["evaluation_date"]),
                "is_selected": is_selected,
            }
        )

    return {
        "models": models,
        "selected_model": selected_model_name,
        "ml_acceptance_thresholds_status": "Pending Business Approval",
        "note": "Offline model evaluation metrics must not be confused with live business churn rates.",
    }
