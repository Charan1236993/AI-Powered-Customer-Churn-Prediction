"""Streamlit screen renderers implementing all seven FRD/TDD screens.

Screens covered:
1. Login
2. Manager Dashboard (plus Manager Analytics & Model Performance views)
3. Retention Employee Workspace (Upload, Single, Batch, Results, Own History)
4. Prediction Results (label mapping Churn/No Churn, risk, non-causal SHAP)
5. User Administration (Manager only)
6. Audit Records (Manager only)
7. Batch Validation and Results (CSV/XLSX <= 10 MB, <= 10,000 rows, partial batch)
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import streamlit as st

from frontend.api_client import ApiClientError, ChurnApiClient
from frontend.session import (
    ROLE_MANAGER,
    ROLE_RETENTION_EMPLOYEE,
    expire_session_with_notice,
    get_current_user,
    set_authenticated_session,
)

MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_UPLOAD_RECORDS = 10_000

NON_CAUSAL_FALLBACK = (
    "These SHAP explanations describe how customer features contributed to the "
    "model's predicted churn score and do not establish proof of causation."
)

AUDIT_ACTION_OPTIONS = (
    "",
    "CREATE_USER",
    "UPDATE_USER",
    "ROLE_CHANGE",
    "PASSWORD_RESET",
    "DEACTIVATE_USER",
)


def _handle_api_error(exc: ApiClientError) -> None:
    """Handle API errors gracefully without exposing internals or secrets."""
    if exc.status_code == 401:
        expire_session_with_notice(
            st.session_state,
            exc.message or "Your session is invalid, expired, or revoked. Please sign in again.",
        )
        st.rerun()
    elif exc.status_code == 403:
        st.error(f"Access denied: {exc.message}")
    elif exc.is_connection_error:
        st.error(exc.message)
    else:
        st.error(exc.message)


def _risk_badge(risk_category: str) -> str:
    label_map = {
        "High": "High Risk",
        "Medium": "Medium Risk",
        "Low": "Low Risk",
    }
    return label_map.get(str(risk_category), str(risk_category))


# ---------------------------------------------------------------------------
# Screen 1: Login
# ---------------------------------------------------------------------------
def render_login_screen(client: ChurnApiClient) -> None:
    _, col, _ = st.columns([1, 1.6, 1])
    with col:
        st.markdown("## Customer Churn Prediction & Retention")
        st.caption(
            "Decision-support application for Telecommunications · "
            "Sign in with your authorized account."
        )

        notice = st.session_state.pop("logout_notice", None)
        if isinstance(notice, dict):
            if notice.get("level") == "success":
                st.success(notice.get("message", "Logged out."))
            else:
                st.warning(notice.get("message", "Local session cleared."))

        with st.form("login_form", clear_on_submit=True):
            identifier = st.text_input(
                "Username or Email",
                placeholder="name@company.com",
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password",
            )
            submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

        if submitted:
            if not identifier.strip() or not password:
                st.error("Please enter both your username/email and password.")
            else:
                with st.spinner("Authenticating..."):
                    try:
                        response = client.login(identifier.strip(), password)
                    except ApiClientError as exc:
                        st.error(exc.message)
                        return
                set_authenticated_session(st.session_state, response)
                st.rerun()

        st.info(
            "All predictions are decision-support estimates. This application does not "
            "automatically cancel subscriptions, contact customers, or issue offers."
        )


# ---------------------------------------------------------------------------
# Screen 4: Reusable Prediction Results & SHAP Panel
# ---------------------------------------------------------------------------
def render_prediction_results_panel(prediction: dict[str, Any]) -> None:
    predicted_label = prediction.get("predicted_label", "Unknown")
    prob = float(prediction.get("churn_probability", 0.0))
    risk_category = str(prediction.get("risk_category", "Unknown"))
    customer_ref = prediction.get("customer_reference", "N/A")
    model_version = prediction.get("model_version", "N/A")
    model_name = prediction.get("model_name", "")

    st.subheader(f"Prediction Result — {customer_ref}")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Predicted Class", predicted_label)
    m2.metric("Churn Probability", f"{prob * 100:.2f}%")
    m3.metric("Risk Category", _risk_badge(risk_category))
    m4.metric("Model", f"{model_name} v{model_version}".strip())

    thresholds = prediction.get("risk_thresholds")
    if isinstance(thresholds, dict):
        st.caption(
            f"Risk threshold status: **{thresholds.get('status', 'Pending Business Approval')}** "
            f"(configurable dev cutoffs: Low < {thresholds.get('low_upper_bound', 0.33):.2f}, "
            f"High ≥ {thresholds.get('high_lower_bound', 0.66):.2f})."
        )

    explanation = prediction.get("explanation")
    if isinstance(explanation, dict) and explanation.get("factors"):
        st.markdown("#### Important Contributing Factors (SHAP)")
        disclaimer = explanation.get("disclaimer") or NON_CAUSAL_FALLBACK
        st.info(disclaimer)

        factors = explanation["factors"]
        rows = []
        for f in factors:
            direction_raw = str(f.get("direction", "neutral"))
            if direction_raw == "increases_churn_risk":
                direction_label = "Increases Churn Risk"
            elif direction_raw == "decreases_churn_risk":
                direction_label = "Decreases Churn Risk"
            else:
                direction_label = "Neutral"
            rows.append(
                {
                    "Feature": f.get("feature"),
                    "Customer Value": f.get("value"),
                    "SHAP Contribution": float(f.get("shap_value", 0.0)),
                    "Direction of Influence": direction_label,
                }
            )
        factors_df = pd.DataFrame(rows)
        st.dataframe(factors_df, use_container_width=True, hide_index=True)

        chart_df = factors_df[["Feature", "SHAP Contribution"]].set_index("Feature")
        st.bar_chart(chart_df)
    else:
        st.caption("No SHAP explanation factors are attached to this prediction.")


# ---------------------------------------------------------------------------
# Screen 2: Manager Dashboard
# ---------------------------------------------------------------------------
def render_manager_dashboard(client: ChurnApiClient, token: str) -> None:
    st.title("Manager Dashboard")
    st.caption("Overall churn prediction summary, risk distribution, and operational history.")

    with st.spinner("Loading management dashboard..."):
        try:
            data = client.get_dashboard_summary(token)
        except ApiClientError as exc:
            _handle_api_error(exc)
            return

    total_preds = int(data.get("total_predictions", 0))
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Customers Analysed", int(data.get("total_customers", 0)))
    c2.metric("Total Predictions", total_preds)
    c3.metric("Predicted Churn", int(data.get("churn_count", 0)))
    c4.metric("Predicted No Churn", int(data.get("no_churn_count", 0)))
    c5.metric("Predicted Churn Rate", f"{float(data.get('churn_percentage', 0.0)):.2f}%")

    thresholds = data.get("risk_thresholds") or {}
    st.caption(
        f"Risk thresholds: **{thresholds.get('status', 'Pending Business Approval')}** · "
        f"Low < {thresholds.get('low_upper_bound', 0.33):.2f}, "
        f"Medium {thresholds.get('low_upper_bound', 0.33):.2f}–{thresholds.get('high_lower_bound', 0.66):.2f}, "
        f"High ≥ {thresholds.get('high_lower_bound', 0.66):.2f}"
    )

    if total_preds == 0:
        st.info(
            "No predictions have been recorded yet. Upload a customer dataset or run a "
            "single prediction to populate dashboard metrics and analytics."
        )
    else:
        st.subheader("Customer Risk Distribution")
        risk = data.get("risk_distribution") or {}
        r1, r2, r3 = st.columns(3)
        r1.metric("Low Risk", int(risk.get("Low", 0)))
        r2.metric("Medium Risk", int(risk.get("Medium", 0)))
        r3.metric("High Risk", int(risk.get("High", 0)))

        risk_df = pd.DataFrame(
            [
                {"Risk Category": "Low Risk", "Customers": int(risk.get("Low", 0))},
                {"Risk Category": "Medium Risk", "Customers": int(risk.get("Medium", 0))},
                {"Risk Category": "High Risk", "Customers": int(risk.get("High", 0))},
            ]
        ).set_index("Risk Category")
        st.bar_chart(risk_df)

        analytics = data.get("analytics") or {}
        trends = analytics.get("churn_trends") or []
        if trends:
            st.subheader("Churn Trends")
            trend_df = pd.DataFrame(trends).rename(
                columns={
                    "date": "Date",
                    "churn_count": "Churn",
                    "no_churn_count": "No Churn",
                    "total": "Total",
                }
            )
            st.line_chart(trend_df.set_index("Date")[["Churn", "No Churn"]])

    st.divider()
    col_u, col_m = st.columns(2)
    with col_u:
        st.subheader("Upload Batch Summary")
        up = data.get("upload_summary") or {}
        up_df = pd.DataFrame(
            [
                {"Status": "Total Uploads", "Count": int(up.get("total_uploads", 0))},
                {"Status": "Completed", "Count": int(up.get("completed_uploads", 0))},
                {"Status": "Partial Success", "Count": int(up.get("partial_success_uploads", 0))},
                {"Status": "Validation Failed", "Count": int(up.get("validation_failed_uploads", 0))},
                {"Status": "Failed", "Count": int(up.get("failed_uploads", 0))},
            ]
        )
        st.dataframe(up_df, use_container_width=True, hide_index=True)

    with col_m:
        st.subheader("Selected Model (Offline Evaluation)")
        sel = data.get("selected_model")
        if isinstance(sel, dict):
            st.markdown(f"**{sel.get('model_name')}** (`v{sel.get('model_version')}`)")
            sm1, sm2, sm3 = st.columns(3)
            sm1.metric("Recall", f"{float(sel.get('offline_recall', 0.0)):.4f}")
            sm2.metric("F1-score", f"{float(sel.get('offline_f1_score', 0.0)):.4f}")
            sm3.metric("ROC-AUC", f"{float(sel.get('offline_roc_auc', 0.0)):.4f}")
            st.caption(str(sel.get("note", "")))
        else:
            st.caption("No selected model evaluation metrics found.")

    recent = data.get("recent_predictions") or []
    st.subheader("Recent Prediction History")
    if recent:
        recent_df = pd.DataFrame(recent).rename(
            columns={
                "prediction_id": "ID",
                "customer_reference": "Customer Ref",
                "predicted_label": "Prediction",
                "churn_probability": "Churn Probability",
                "risk_category": "Risk Category",
                "batch_id": "Batch ID",
                "model_version": "Model Version",
                "prediction_date": "Timestamp",
            }
        )
        recent_df["Churn Probability"] = recent_df["Churn Probability"].map(lambda x: f"{float(x)*100:.2f}%")
        st.dataframe(
            recent_df[
                [
                    "ID",
                    "Customer Ref",
                    "Prediction",
                    "Churn Probability",
                    "Risk Category",
                    "Batch ID",
                    "Model Version",
                    "Timestamp",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.caption("No recent predictions available.")


# ---------------------------------------------------------------------------
# Manager Analytics View (FR-010 via GET /dashboard/summary)
# ---------------------------------------------------------------------------
def render_analytics_view(client: ChurnApiClient, token: str) -> None:
    st.title("Customer Churn Analytics")
    st.caption("Breakdowns derived from validated, predicted customer records.")

    with st.spinner("Loading churn analytics..."):
        try:
            data = client.get_dashboard_summary(token)
        except ApiClientError as exc:
            _handle_api_error(exc)
            return

    if int(data.get("total_predictions", 0)) == 0:
        st.info("No prediction data available yet for analytics.")
        return

    analytics = data.get("analytics") or {}

    def _show_breakdown(title: str, items: list[dict[str, Any]]) -> None:
        st.subheader(title)
        if not items:
            st.caption("No data available.")
            return
        df = pd.DataFrame(items).rename(
            columns={
                "category": "Category",
                "total": "Total",
                "churn_count": "Churn",
                "no_churn_count": "No Churn",
                "churn_percentage": "Churn %",
            }
        )
        st.dataframe(df[["Category", "Total", "Churn", "No Churn", "Churn %"]], use_container_width=True, hide_index=True)
        st.bar_chart(df.set_index("Category")[["Churn", "No Churn"]])

    col1, col2 = st.columns(2)
    with col1:
        _show_breakdown("Contract Type Analysis", analytics.get("contract_analysis") or [])
        _show_breakdown("Internet Service Analysis", analytics.get("internet_service_analysis") or [])
    with col2:
        _show_breakdown("Tenure Analysis", analytics.get("tenure_analysis") or [])
        _show_breakdown("Payment Method Analysis", analytics.get("payment_method_analysis") or [])

    st.subheader("Important Churn Factors (Aggregated SHAP)")
    factors = analytics.get("important_churn_factors") or []
    st.info(analytics.get("explainability_disclaimer") or NON_CAUSAL_FALLBACK)
    if factors:
        fdf = pd.DataFrame(factors).rename(
            columns={
                "feature": "Feature",
                "mean_abs_shap": "Mean |SHAP|",
                "mean_shap": "Mean Signed SHAP",
                "occurrences": "Occurrences",
            }
        )
        st.dataframe(fdf, use_container_width=True, hide_index=True)
    else:
        st.caption("No SHAP explanation records available yet.")


# ---------------------------------------------------------------------------
# Manager Model Performance View (GET /model/metrics)
# ---------------------------------------------------------------------------
def render_model_performance(client: ChurnApiClient, token: str) -> None:
    st.title("Model Performance")
    st.caption("Offline evaluation metrics stored during model training (not live churn rates).")

    with st.spinner("Loading model evaluation metrics..."):
        try:
            data = client.get_model_metrics(token)
        except ApiClientError as exc:
            _handle_api_error(exc)
            return

    st.info(
        f"ML acceptance thresholds status: "
        f"**{data.get('ml_acceptance_thresholds_status', 'Pending Business Approval')}**. "
        f"{data.get('note', '')}"
    )

    models = data.get("models") or []
    if not models:
        st.warning("No model evaluation records found.")
        return

    st.markdown(f"**Selected Model:** `{data.get('selected_model')}`")

    rows = []
    for m in models:
        rows.append(
            {
                "Model": m.get("model_name"),
                "Version": m.get("model_version"),
                "Selected": "Yes" if m.get("is_selected") else "No",
                "Accuracy": round(float(m.get("accuracy", 0.0)), 4),
                "Precision": round(float(m.get("precision", 0.0)), 4),
                "Recall": round(float(m.get("recall", 0.0)), 4),
                "F1-score": round(float(m.get("f1_score", 0.0)), 4),
                "ROC-AUC": round(float(m.get("roc_auc", 0.0)), 4),
                "Evaluation Dataset": m.get("evaluation_dataset"),
                "Evaluation Method": m.get("evaluation_method"),
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.subheader("Confusion Matrices (Held-Out Test Split)")
    cols = st.columns(len(models))
    for col, m in zip(cols, models):
        with col:
            title = f"{m.get('model_name')} {'(Selected)' if m.get('is_selected') else ''}"
            st.markdown(f"**{title}**")
            cm = m.get("confusion_matrix")
            if isinstance(cm, list) and len(cm) == 2:
                cm_df = pd.DataFrame(
                    cm,
                    index=["Actual No Churn", "Actual Churn"],
                    columns=["Pred No Churn", "Pred Churn"],
                )
                st.dataframe(cm_df, use_container_width=True)
            st.caption(f"Evaluated: {m.get('evaluation_date')}")


# ---------------------------------------------------------------------------
# Screen 7 (Part 1): Customer Upload (POST /customers/upload)
# ---------------------------------------------------------------------------
def render_customer_upload(client: ChurnApiClient, token: str) -> None:
    st.title("Customer Data Upload")
    st.caption("Upload CSV (.csv) or Excel (.xlsx) customer datasets · Max 10 MB · Max 10,000 rows.")

    uploaded_file = st.file_uploader(
        "Choose a CSV or Excel file",
        type=["csv", "xlsx"],
        help="Maximum file size: 10 MB. Maximum records: 10,000.",
    )

    if uploaded_file is not None:
        raw_bytes = uploaded_file.getvalue()
        size_mb = len(raw_bytes) / (1024 * 1024)
        st.write(f"**Selected file:** `{uploaded_file.name}` ({size_mb:.2f} MB)")

        if len(raw_bytes) > MAX_UPLOAD_SIZE_BYTES:
            st.error("File exceeds the maximum allowed size of 10 MB.")
        elif st.button("Validate & Upload Dataset", type="primary"):
            mime = (
                "text/csv"
                if uploaded_file.name.lower().endswith(".csv")
                else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
            with st.spinner("Uploading and validating customer records..."):
                try:
                    result = client.upload_customers(token, uploaded_file.name, raw_bytes, mime)
                except ApiClientError as exc:
                    _handle_api_error(exc)
                    return
            st.session_state["last_upload_result"] = result
            if result.get("upload_status") == "VALIDATED":
                st.success(
                    f"Upload validated (Upload ID: {result.get('upload_id')}). "
                    "Proceed to Batch Prediction to generate churn predictions."
                )
            else:
                st.warning(
                    f"Upload completed with status `{result.get('upload_status')}` "
                    "(no valid records eligible for prediction)."
                )

    last_upload = st.session_state.get("last_upload_result")
    if isinstance(last_upload, dict):
        st.divider()
        st.subheader(f"Latest Upload Validation Summary (Upload ID: {last_upload.get('upload_id')})")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Records", int(last_upload.get("total_records", 0)))
        c2.metric("Valid Records", int(last_upload.get("valid_records", 0)))
        c3.metric("Invalid Records", int(last_upload.get("invalid_records", 0)))
        c4.metric("Duplicates Excluded", int(last_upload.get("duplicate_count", 0)))

        st.caption(
            f"Status: **{last_upload.get('upload_status')}** · "
            f"Duplicate rule: **{last_upload.get('duplicate_rule_status', 'Pending Business Approval')}**"
        )

        errors = last_upload.get("validation_errors") or []
        if errors:
            err_rows = [
                {
                    "Row": e.get("row_number"),
                    "Customer Ref": e.get("customer_reference"),
                    "Type": e.get("error_type"),
                    "Details": "; ".join(e.get("errors") or []),
                }
                for e in errors
            ]
            st.markdown("##### Validation Errors")
            st.dataframe(pd.DataFrame(err_rows), use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# Single Customer Prediction (POST /predict/single)
# ---------------------------------------------------------------------------
def render_single_prediction(client: ChurnApiClient, token: str) -> None:
    st.title("Single Customer Prediction")
    st.caption("Enter customer attributes to calculate churn probability, risk category, and SHAP factors.")

    with st.form("single_prediction_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            customer_reference = st.text_input("Customer Reference *", placeholder="e.g., CUST-1001")
            gender = st.selectbox("Gender", ["Female", "Male"])
            senior_citizen = st.selectbox("Senior Citizen", [0, 1], format_func=lambda x: "Yes (1)" if x == 1 else "No (0)")
            partner = st.selectbox("Partner", ["Yes", "No"])
            dependents = st.selectbox("Dependents", ["Yes", "No"])
            tenure = st.number_input("Tenure (months)", min_value=0, max_value=240, value=12, step=1)
        with col2:
            phone_service = st.selectbox("Phone Service", ["Yes", "No"])
            multiple_lines = st.selectbox("Multiple Lines", ["No", "Yes", "No phone service"])
            internet_service = st.selectbox("Internet Service", ["DSL", "Fiber optic", "No"])
            online_security = st.selectbox("Online Security", ["No", "Yes", "No internet service"])
            online_backup = st.selectbox("Online Backup", ["No", "Yes", "No internet service"])
            device_protection = st.selectbox("Device Protection", ["No", "Yes", "No internet service"])
        with col3:
            tech_support = st.selectbox("Tech Support", ["No", "Yes", "No internet service"])
            streaming_tv = st.selectbox("Streaming TV", ["No", "Yes", "No internet service"])
            streaming_movies = st.selectbox("Streaming Movies", ["No", "Yes", "No internet service"])
            contract = st.selectbox("Contract", ["Month-to-month", "One year", "Two year"])
            paperless_billing = st.selectbox("Paperless Billing", ["Yes", "No"])
            payment_method = st.selectbox(
                "Payment Method",
                [
                    "Electronic check",
                    "Mailed check",
                    "Bank transfer (automatic)",
                    "Credit card (automatic)",
                ],
            )

        b1, b2, b3 = st.columns([1, 1, 1])
        with b1:
            monthly_charges = st.number_input("Monthly Charges", min_value=0.0, value=65.0, step=0.5)
        with b2:
            total_charges = st.number_input("Total Charges", min_value=0.0, value=780.0, step=1.0)
        with b3:
            top_k = st.slider("Top SHAP Factors", min_value=3, max_value=10, value=5)

        submitted = st.form_submit_button("Generate Prediction", type="primary", use_container_width=True)

    if submitted:
        if not customer_reference.strip():
            st.error("Customer Reference is required.")
        else:
            payload = {
                "customer_reference": customer_reference.strip(),
                "gender": gender,
                "senior_citizen": int(senior_citizen),
                "partner": partner,
                "dependents": dependents,
                "tenure": int(tenure),
                "phone_service": phone_service,
                "multiple_lines": multiple_lines,
                "internet_service": internet_service,
                "online_security": online_security,
                "online_backup": online_backup,
                "device_protection": device_protection,
                "tech_support": tech_support,
                "streaming_tv": streaming_tv,
                "streaming_movies": streaming_movies,
                "contract": contract,
                "paperless_billing": paperless_billing,
                "payment_method": payment_method,
                "monthly_charges": float(monthly_charges),
                "total_charges": float(total_charges),
            }
            with st.spinner("Generating churn prediction and SHAP explanation..."):
                try:
                    result = client.predict_single(
                        token,
                        payload,
                        include_explanation=True,
                        top_k=int(top_k),
                    )
                except ApiClientError as exc:
                    _handle_api_error(exc)
                    return
            st.session_state["last_single_prediction"] = result
            st.success("Prediction generated and saved to prediction history.")

    last_pred = st.session_state.get("last_single_prediction")
    if isinstance(last_pred, dict):
        st.divider()
        render_prediction_results_panel(last_pred)


# ---------------------------------------------------------------------------
# Screen 7 (Part 2): Batch Prediction & Results (POST /predict/batch)
# ---------------------------------------------------------------------------
def render_batch_prediction(client: ChurnApiClient, token: str) -> None:
    st.title("Batch Validation & Prediction Results")
    st.caption(
        "Process a validated upload ID. Valid records proceed even when other records "
        "fail validation or are flagged as duplicates."
    )

    last_upload = st.session_state.get("last_upload_result")
    default_id = int(last_upload["upload_id"]) if isinstance(last_upload, dict) and last_upload.get("upload_id") else 1

    with st.form("batch_predict_form"):
        c1, c2, c3 = st.columns([1.2, 1, 1])
        with c1:
            upload_id = st.number_input("Upload ID", min_value=1, value=default_id, step=1)
        with c2:
            include_explanation = st.checkbox("Include SHAP Explanations", value=True)
        with c3:
            top_k = st.slider("Top Factors per Record", min_value=3, max_value=10, value=5)
        run_btn = st.form_submit_button("Run Batch Prediction", type="primary", use_container_width=True)

    if run_btn:
        with st.spinner("Running batch churn predictions..."):
            try:
                batch_result = client.predict_batch(
                    token,
                    int(upload_id),
                    include_explanation=bool(include_explanation),
                    top_k=int(top_k),
                )
            except ApiClientError as exc:
                _handle_api_error(exc)
                return
        st.session_state["last_batch_result"] = batch_result
        status = batch_result.get("upload_status")
        if status == "COMPLETED":
            st.success("Batch processing completed successfully for all records.")
        elif status == "PARTIAL_SUCCESS":
            st.warning(
                "Batch completed with PARTIAL_SUCCESS: valid predictions were saved, "
                "while invalid/duplicate/failed records are reported below."
            )
        else:
            st.error(f"Batch finished with status: {status}.")

    result = st.session_state.get("last_batch_result")
    if isinstance(result, dict):
        st.divider()
        st.subheader(f"Batch Result — Upload ID {result.get('upload_id')} ({result.get('upload_status')})")

        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("Total", int(result.get("total_records", 0)))
        m2.metric("Valid", int(result.get("valid_records", 0)))
        m3.metric("Invalid", int(result.get("invalid_records", 0)))
        m4.metric("Duplicates", int(result.get("duplicate_count", 0)))
        m5.metric("Successful", int(result.get("successful_records", 0)))
        m6.metric("Failed", int(result.get("failed_records", 0)))

        st.caption(
            f"Validation count check: `{result.get('total_records')} = {result.get('valid_records')} + {result.get('invalid_records')}` · "
            f"Final processing count check: `{result.get('total_records')} = {result.get('successful_records')} + {result.get('failed_records')}` · "
            f"Duplicate rule: **{result.get('duplicate_rule_status', 'Pending Business Approval')}**"
        )

        val_errors = result.get("validation_errors") or []
        proc_errors = result.get("processing_errors") or []
        if val_errors or proc_errors:
            with st.expander(f"Excluded / Failed Records ({len(val_errors) + len(proc_errors)})", expanded=True):
                combined = []
                for e in val_errors:
                    combined.append(
                        {
                            "Stage": "Validation",
                            "Row": e.get("row_number"),
                            "Customer Ref": e.get("customer_reference"),
                            "Type": e.get("error_type"),
                            "Details": "; ".join(e.get("errors") or []),
                        }
                    )
                for e in proc_errors:
                    combined.append(
                        {
                            "Stage": "Processing",
                            "Row": e.get("row_number"),
                            "Customer Ref": e.get("customer_reference"),
                            "Type": e.get("error_type"),
                            "Details": "; ".join(e.get("errors") or []),
                        }
                    )
                st.dataframe(pd.DataFrame(combined), use_container_width=True, hide_index=True)

        preds = result.get("predictions") or []
        if preds:
            st.markdown(f"##### Generated Predictions ({len(preds)})")
            pred_df = pd.DataFrame(preds).rename(
                columns={
                    "prediction_id": "Prediction ID",
                    "customer_reference": "Customer Ref",
                    "predicted_label": "Prediction",
                    "churn_probability": "Churn Probability",
                    "risk_category": "Risk Category",
                    "model_version": "Model Version",
                }
            )
            pred_df["Churn Probability"] = pred_df["Churn Probability"].map(lambda x: f"{float(x)*100:.2f}%")
            st.dataframe(
                pred_df[["Prediction ID", "Customer Ref", "Prediction", "Churn Probability", "Risk Category", "Model Version"]],
                use_container_width=True,
                hide_index=True,
            )

            options = [f"{p['prediction_id']} — {p['customer_reference']}" for p in preds]
            selected = st.selectbox("Inspect Prediction & SHAP Factors", options)
            if selected:
                chosen_id = int(selected.split(" — ", 1)[0])
                chosen = next((p for p in preds if int(p["prediction_id"]) == chosen_id), None)
                if chosen:
                    st.divider()
                    render_prediction_results_panel(chosen)


# ---------------------------------------------------------------------------
# Employee Prediction Results Screen (Screen 4 shortcut)
# ---------------------------------------------------------------------------
def render_prediction_results_view() -> None:
    st.title("Prediction Results")
    last_single = st.session_state.get("last_single_prediction")
    if isinstance(last_single, dict):
        render_prediction_results_panel(last_single)
        return

    last_batch = st.session_state.get("last_batch_result")
    if isinstance(last_batch, dict) and last_batch.get("predictions"):
        preds = last_batch["predictions"]
        st.caption(f"Showing predictions from Batch Upload ID `{last_batch.get('upload_id')}`.")
        options = [f"{p['prediction_id']} — {p['customer_reference']}" for p in preds]
        selected = st.selectbox("Select Customer Prediction", options)
        chosen_id = int(selected.split(" — ", 1)[0])
        chosen = next((p for p in preds if int(p["prediction_id"]) == chosen_id), None)
        if chosen:
            render_prediction_results_panel(chosen)
        return

    st.info("No prediction results yet in this session. Run a Single or Batch Prediction first.")


# ---------------------------------------------------------------------------
# Prediction History (GET /predictions/history)
# ---------------------------------------------------------------------------
def render_prediction_history(client: ChurnApiClient, token: str, role: str) -> None:
    if role == ROLE_MANAGER:
        st.title("Prediction History")
        st.caption("Authorized application-wide prediction records.")
    else:
        st.title("Own Prediction History")
        st.caption("Your authorized prediction records only (enforced by backend authorization).")

    with st.expander("Filters", expanded=True):
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            customer_ref = st.text_input("Customer Reference")
        with f2:
            risk_filter = st.selectbox("Risk Category", ["", "Low", "Medium", "High"])
        with f3:
            batch_filter = st.text_input("Batch ID")
        with f4:
            user_filter = st.text_input("User ID") if role == ROLE_MANAGER else ""

        p1, p2 = st.columns(2)
        with p1:
            limit = st.selectbox("Rows per page", [20, 50, 100], index=0)
        with p2:
            page = st.number_input("Page", min_value=1, value=1, step=1)

    parsed_batch_id = int(batch_filter.strip()) if batch_filter.strip().isdigit() else None
    parsed_user_id = int(user_filter.strip()) if user_filter.strip().isdigit() else None
    offset = (int(page) - 1) * int(limit)

    with st.spinner("Loading prediction history..."):
        try:
            data = client.get_prediction_history(
                token,
                customer_reference=customer_ref.strip() or None,
                risk_category=risk_filter or None,
                batch_id=parsed_batch_id,
                user_id=parsed_user_id,
                limit=int(limit),
                offset=offset,
            )
        except ApiClientError as exc:
            _handle_api_error(exc)
            return

    items = data.get("predictions") or []
    total = int(data.get("total", 0))
    st.write(f"Showing **{len(items)}** of **{total}** record(s).")

    if not items:
        st.info("No prediction records match your criteria.")
        return

    df = pd.DataFrame(items).rename(
        columns={
            "prediction_id": "ID",
            "customer_reference": "Customer Ref",
            "user_full_name": "Generated By",
            "predicted_label": "Prediction",
            "churn_probability": "Churn Probability",
            "risk_category": "Risk Category",
            "batch_id": "Batch ID",
            "model_version": "Model Version",
            "prediction_date": "Timestamp",
        }
    )
    df["Churn Probability"] = df["Churn Probability"].map(lambda x: f"{float(x)*100:.2f}%")
    st.dataframe(
        df[
            [
                "ID",
                "Customer Ref",
                "Generated By",
                "Prediction",
                "Churn Probability",
                "Risk Category",
                "Batch ID",
                "Model Version",
                "Timestamp",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )

    options = [f"{r['prediction_id']} — {r['customer_reference']}" for r in items]
    chosen_label = st.selectbox("View Explanation Details", options)
    if chosen_label:
        chosen_id = int(chosen_label.split(" — ", 1)[0])
        chosen = next((r for r in items if int(r["prediction_id"]) == chosen_id), None)
        if chosen:
            with st.expander("Selected Record Explanation", expanded=False):
                render_prediction_results_panel(chosen)


# ---------------------------------------------------------------------------
# Screen 5: User Administration (Manager Only)
# ---------------------------------------------------------------------------
def render_user_administration(client: ChurnApiClient, token: str) -> None:
    st.title("User Administration")
    st.caption("Manager-only account management. All mutations are recorded in audit logs.")

    current_user = get_current_user(st.session_state)

    with st.spinner("Loading registered users..."):
        try:
            data = client.list_users(token)
        except ApiClientError as exc:
            _handle_api_error(exc)
            return

    users = data.get("users") or []
    st.subheader(f"Registered Users ({len(users)})")
    if users:
        display_df = pd.DataFrame(users).rename(
            columns={
                "user_id": "User ID",
                "full_name": "Full Name",
                "username": "Username",
                "email": "Email",
                "role_display": "Role",
                "account_status": "Status",
                "created_at": "Created At",
            }
        )
        st.dataframe(
            display_df[["User ID", "Full Name", "Username", "Email", "Role", "Status", "Created At"]],
            use_container_width=True,
            hide_index=True,
        )

    tab_create, tab_update, tab_deactivate = st.tabs(
        ["Create User", "Update User / Role / Reset Password", "Deactivate User"]
    )

    with tab_create:
        with st.form("create_user_form", clear_on_submit=True):
            full_name = st.text_input("Full Name *")
            email = st.text_input("Email *")
            username = st.text_input("Username (optional)")
            password = st.text_input(
                "Initial Password *",
                type="password",
                help="Minimum 12 characters with uppercase, lowercase, digit, and special character.",
            )
            role = st.selectbox(
                "Role *",
                [ROLE_RETENTION_EMPLOYEE, ROLE_MANAGER],
                format_func=lambda r: "Manager" if r == ROLE_MANAGER else "Customer Retention Employee",
            )
            create_btn = st.form_submit_button("Create User Account", type="primary")

        if create_btn:
            try:
                created = client.create_user(
                    token,
                    full_name=full_name,
                    email=email,
                    username=username or None,
                    password=password,
                    role=role,
                )
            except ApiClientError as exc:
                _handle_api_error(exc)
            else:
                st.success(f"Created account for {created.get('email')} (User ID: {created.get('user_id')}).")
                st.rerun()

    with tab_update:
        if not users:
            st.caption("No users available.")
        else:
            user_map = {
                f"{u['user_id']} — {u['full_name']} ({u['email']})": u
                for u in users
            }
            selected_label = st.selectbox("Select User to Update", list(user_map.keys()))
            target = user_map[selected_label]

            with st.form("update_user_form", clear_on_submit=True):
                upd_name = st.text_input("Full Name", value=str(target.get("full_name", "")))
                upd_email = st.text_input("Email", value=str(target.get("email", "")))
                upd_username = st.text_input("Username (leave blank to clear)", value=str(target.get("username") or ""))
                upd_role = st.selectbox(
                    "Role",
                    [ROLE_RETENTION_EMPLOYEE, ROLE_MANAGER],
                    index=0 if target.get("role") == ROLE_RETENTION_EMPLOYEE else 1,
                    format_func=lambda r: "Manager" if r == ROLE_MANAGER else "Customer Retention Employee",
                )
                upd_password = st.text_input(
                    "Reset Password (optional)",
                    type="password",
                    help="Leave empty to keep the current password unchanged.",
                )
                update_btn = st.form_submit_button("Save Changes", type="primary")

            if update_btn:
                updates: dict[str, Any] = {
                    "full_name": upd_name.strip(),
                    "email": upd_email.strip(),
                    "username": upd_username.strip() or None,
                    "role": upd_role,
                }
                if upd_password:
                    updates["password"] = upd_password
                try:
                    updated = client.update_user(token, int(target["user_id"]), updates)
                except ApiClientError as exc:
                    _handle_api_error(exc)
                else:
                    st.success(f"Updated account for User ID {updated.get('user_id')}.")
                    st.rerun()

    with tab_deactivate:
        active_users = [u for u in users if u.get("is_active")]
        if not active_users:
            st.caption("No active users available.")
        else:
            deact_map = {
                f"{u['user_id']} — {u['full_name']} ({u['email']})": u
                for u in active_users
            }
            chosen_deact = st.selectbox("Select Active User to Deactivate", list(deact_map.keys()))
            target_d = deact_map[chosen_deact]
            if int(target_d["user_id"]) == int(current_user.get("user_id", -1)):
                st.warning("Safety rule: You cannot deactivate your own currently signed-in account.")
            if st.button("Deactivate Account", type="secondary"):
                try:
                    client.deactivate_user(token, int(target_d["user_id"]))
                except ApiClientError as exc:
                    _handle_api_error(exc)
                else:
                    st.success(f"Deactivated User ID {target_d['user_id']}.")
                    st.rerun()


# ---------------------------------------------------------------------------
# Screen 6: Audit Records (Manager Only)
# ---------------------------------------------------------------------------
def render_audit_records(client: ChurnApiClient, token: str) -> None:
    st.title("User Administration Audit Records")
    st.caption("Manager-only audit log of user account administration events (non-sensitive fields only).")

    with st.expander("Filters & Pagination", expanded=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            actor_id = st.text_input("Actor User ID")
        with c2:
            target_id = st.text_input("Target User ID")
        with c3:
            action = st.selectbox("Action", AUDIT_ACTION_OPTIONS)

        p1, p2 = st.columns(2)
        with p1:
            limit = st.selectbox("Rows per page", [20, 50, 100], index=0, key="audit_limit")
        with p2:
            page = st.number_input("Page", min_value=1, value=1, step=1, key="audit_page")

    parsed_actor = int(actor_id.strip()) if actor_id.strip().isdigit() else None
    parsed_target = int(target_id.strip()) if target_id.strip().isdigit() else None
    offset = (int(page) - 1) * int(limit)

    with st.spinner("Loading audit records..."):
        try:
            data = client.get_audit_logs(
                token,
                actor_user_id=parsed_actor,
                target_user_id=parsed_target,
                action=action or None,
                limit=int(limit),
                offset=offset,
            )
        except ApiClientError as exc:
            _handle_api_error(exc)
            return

    logs = data.get("audit_logs") or []
    total = int(data.get("total", 0))
    st.write(f"Showing **{len(logs)}** of **{total}** audit record(s).")

    if not logs:
        st.info("No audit records match your filters.")
        return

    rows = [
        {
            "Audit ID": item.get("audit_id"),
            "Performed By": f"{item.get('actor_full_name')} (#{item.get('actor_user_id')})",
            "Action": item.get("action"),
            "Target Account": f"{item.get('target_full_name')} (#{item.get('target_user_id')})",
            "Timestamp": item.get("action_timestamp"),
            "Details": json.dumps(item.get("details"), sort_keys=True)
            if isinstance(item.get("details"), dict)
            else str(item.get("details", "")),
        }
        for item in logs
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
