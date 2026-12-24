# Functional Requirements Document (FRD)

## AI-Powered Customer Churn Prediction & Retention System

> **Public Documentation Notice:** This Markdown FRD consolidates functional requirements from `Customer_Churn_Prediction_FRD_V1.2.docx` (Draft for Review) and aligns them with the current implemented codebase (React + TypeScript + Vite frontend, legacy Streamlit frontend, FastAPI backend, SQLite database, ML/SHAP pipeline, and optional local Ollama LLM proxy). Personal names, emails, signatures, local computer paths, live database records, secrets, and restricted third-party branding assets are intentionally excluded.

---

## 1. Document Control and Version History

| Field | Value |
| :--- | :--- |
| **Document Title** | Functional Requirements Document (FRD) |
| **Project** | AI-Powered Customer Churn Prediction & Retention System |
| **Document Version** | `1.3-md` (consolidated from FRD `V1.2` + implemented React/Ollama upgrade) |
| **Document Status** | Draft for Review — **Pending Formal Stakeholder Approval** |
| **Industry Domain** | Telecommunications |
| **Reference Documents** | BRD `V1.1`, FRD `V1.2`, TDD `V1.4`, `04_Testing/Requirements_Traceability_Matrix.md` |
| **Document Date** | 2026-12-24 |

### Version History

| Version | Date | Summary of Changes | Status |
| :--- | :--- | :--- | :--- |
| `1.1` | — | Initial FRD aligned to BRD `V1.1`. | Superseded |
| `1.2` | 2026-12-23 | Complete functional baseline (`FR-001`–`FR-014`, `TC-001`–`TC-039`, `MANAGER`/`RETENTION_EMPLOYEE` roles, audit logging, initial Manager CLI bootstrap, duplicate & partial-batch rules). | Draft for Review |
| `1.3-md` | 2026-12-24 | Public Markdown edition aligned to implemented source code: adds React SPA screen/route mapping (`EXT-REACT-01`), optional local Ollama AI endpoints (`EXT-OLLAMA-01`), Option A batch transaction behavior, and verified test status (`73 passed`). | Draft for Review |

### Document Sign-Off (Pending)

| Role | Approval Status | Name / Signature | Date |
| :--- | :---: | :---: | :---: |
| Business Sponsor | Pending | [Pending Assignment] | [TBD] |
| Business Analyst | Pending | [Pending Assignment] | [TBD] |
| Project Manager | Pending | [Pending Assignment] | [TBD] |
| Development Lead | Pending | [Pending Assignment] | [TBD] |

---

## 2. Introduction

This Functional Requirements Document defines **how** the AI-Powered Customer Churn Prediction & Retention System behaves across user interfaces, REST APIs, validation logic, machine learning inference, explainability, reporting, and security controls. It translates business objectives (`BR-001`–`BR-021`) into testable functional requirements (`FR-001`–`FR-014`), optional AI extensions (`EXT-*`), input/output specifications, workflows, and acceptance criteria.

Audience: developers, QA/testers, business analysts, reviewers, and project stakeholders.

---

## 3. Project Purpose and Objectives

The system helps telecommunications teams identify subscribers at risk of churning, understand prediction-contributing factors, and manage access and prediction records securely.

Core objectives:
1. Provide secure authentication using Argon2 password hashing and signed JWT `HS256` tokens with server-side revocation.
2. Enforce strict backend role-based access control (`MANAGER` vs `RETENTION_EMPLOYEE`).
3. Provide Manager-only user administration, safety rules, and transactional non-sensitive audit logging.
4. Accept and validate CSV (`.csv`) and Excel (`.xlsx`) customer datasets up to **10 MB** and **10,000 rows**.
5. Generate single-customer and batch churn predictions using a reproducible ML pipeline.
6. Output churn probabilities (`0%`–`100%`), consistent business labels (`Churn` / `No Churn`), and configurable risk tiers (`Low`, `Medium`, `High`).
7. Provide customer-level **SHAP** explanations showing factor direction without claiming causation.
8. Provide management dashboards, analytics breakdowns, offline model comparison metrics, and ownership-scoped prediction history.
9. Provide optional, isolated, loopback-only local **Ollama** plain-English explanations and summaries without influencing ML results.

---

## 4. Scope

### 4.1 In Scope
- User login, logout, token revocation, and live DB role/active verification.
- One-time CLI provisioning of the initial `MANAGER` account (no public registration).
- Manager-only user account administration and audit record viewing.
- CSV and XLSX customer dataset upload, schema/value validation, duplicate reporting, and temporary staging cleanup.
- Single-customer and partial-safe batch churn predictions.
- Probability estimation, `Yes`/`No` → `Churn`/`No Churn` label mapping, and `Low`/`Medium`/`High` risk categorization.
- SHAP explainability with non-causal disclaimer.
- Manager dashboard, segment analytics, daily churn trends, upload summaries, and offline model evaluation reporting.
- Ownership-scoped prediction history with filtering and pagination.
- Dual frontends sharing the same FastAPI REST API: **React + TypeScript + Vite** (primary UI) and **Streamlit** (legacy UI).
- Optional isolated local **Ollama** assistant endpoints (`/ai/*`) for informational explanations and summaries.

### 4.2 Out of Scope (Decision-Support Boundary)
The system is strictly a **decision-support application**. It shall **not**:
- Automatically approve or reject customers.
- Automatically contact customers (email/SMS/call).
- Automatically cancel or suspend subscriptions.
- Automatically issue discounts, offers, or retention campaigns.
- Integrate directly with external telecom billing/CRM systems.
- Provide public self-registration.
- Use an LLM (Ollama) to generate, modify, or override churn predictions, probabilities, risk tiers, or retention actions.
- Deploy to cloud/multi-user production infrastructure (V1.0 targets local Windows execution).

---

## 5. Stakeholders and User Roles

### 5.1 Stakeholder Groups (Generic Roles)
- **Business Sponsor** — approves business rules, risk thresholds, ML acceptance targets, and scope.
- **Business Analyst** — maintains requirements and traceability.
- **Project Manager** — tracks milestones, reviews, and sign-offs.
- **Development Lead / Engineering Team** — implements and verifies application components.
- **QA / Testing Team** — executes automated and user acceptance tests.
- **Managers (`MANAGER`)** — review dashboards, analytics, model metrics, history, users, and audit logs.
- **Customer Retention Employees (`RETENTION_EMPLOYEE`)** — upload customer datasets, execute predictions, inspect SHAP explanations, and review their own prediction history.

### 5.2 Application User Roles

| Internal Role Identifier | Display Label | Summary Responsibility |
| :--- | :--- | :--- |
| `MANAGER` | Manager | Analytics, reports, offline model metrics, app-wide prediction history, user administration, audit logs (plus upload/prediction API access). |
| `RETENTION_EMPLOYEE` | Customer Retention Employee | Upload datasets, run single/batch predictions, inspect results and SHAP explanations, view **own** prediction history only. |

---

## 6. System Overview

### 6.1 Functional Modules
1. Authentication & Authorization (`backend/authentication.py`, `backend/dependencies.py`, `backend/routes/auth.py`).
2. User Administration & Initial Manager Bootstrap (`backend/services/user_service.py`, `backend/routes/users.py`, `backend/bootstrap_manager.py`).
3. Audit Logging (`backend/services/audit_service.py`, `backend/routes/audit_logs.py`).
4. Customer Upload, Validation & Temp Staging (`backend/services/upload_service.py`, `backend/routes/customers.py`).
5. ML Training, Inference & SHAP Explainability (`ml/preprocess.py`, `ml/train_model.py`, `ml/predict.py`, `ml/explainability.py`).
6. Prediction Persistence, History, Dashboard & Model Metrics (`backend/services/prediction_service.py`, `backend/routes/{predictions,dashboard,model}.py`).
7. Optional Local AI Assistant (`backend/services/ollama_service.py`, `backend/routes/ai.py`).
8. Primary Web UI — React + TypeScript + Vite (`frontend_react/`).
9. Legacy Web UI — Streamlit (`frontend/`).

### 6.2 Core Operational Guardrails
- Frontends communicate **only** with FastAPI via HTTP REST/JSON. Neither frontend connects to SQLite or Ollama directly.
- React keeps JWT tokens and session prediction outputs strictly in memory (cleared on logout or reload).
- Streamlit keeps JWT tokens strictly in server-side `st.session_state`.
- Backend enforces authentication, revocation, live active status, live role, and record ownership on every protected request.

---

## 7. Functional Requirements (`FR-001`–`FR-014` & Extensions)

### FR-001: User Authentication
- **BRD Mapping:** `BR-001`, `BR-018`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Authenticate active users via `POST /auth/login` accepting `identifier` (username or email, case-insensitive; optional `email`/`username` aliases) and `password`.
  - Verify passwords using **Argon2**; reject invalid credentials (`401`) and deactivated accounts (`403`).
  - Issue signed JWT `HS256` tokens containing `sub`, `jti`, `iat`, `exp` (and optional `iss`/`aud`), configurable expiry (`JWT_EXPIRE_MINUTES`, default `30`), using env-only `JWT_SECRET_KEY` (minimum 32 chars).
  - Support logout via `POST /auth/logout` persisting only `jti` (never raw JWT) in `revoked_tokens`.
  - On backend revocation failure, report failure accurately without claiming server-side logout succeeded, while still clearing local client session state.
- **Test References:** `TC-001`, `TC-002`, `TC-021`, `TC-030`–`TC-034`, `test_auth.py`, `test_users.py`.

### FR-002: Role-Based Access Control
- **BRD Mapping:** `BR-002`, `BR-016`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Enforce `MANAGER` and `RETENTION_EMPLOYEE` permissions on the FastAPI backend.
  - Reload live `role` and `is_active` from SQLite on every protected request so role changes and deactivations take effect on the **next protected request**.
  - Reject unauthenticated/invalid/expired/revoked tokens with `401`; reject insufficient role or cross-user ownership violations with `403`.
- **Test References:** `TC-003`, `TC-022`, `TC-023`, `TC-028`, `TC-029`, `TC-039`, `test_permissions.py`.

### FR-003: Customer Data Upload
- **BRD Mapping:** `BR-003`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Accept `.csv` and `.xlsx` files via `POST /customers/upload` (`multipart/form-data`, field name `file`).
  - Enforce maximum file size **10 MB** (`10 * 1024 * 1024` bytes) and maximum **10,000 rows**.
  - Reject empty, corrupted, oversized, over-limit, or unsupported-format files with sanitized `400` errors.
  - Record upload metadata in `upload_history`, return an `upload_id`, and stage valid files temporarily without permanently storing raw uploads.
- **Test References:** `TC-004`–`TC-006`, `TC-025`, `TC-026`, `test_upload.py`, `PT-005`.

### FR-004: Customer Data Validation
- **BRD Mapping:** `BR-004`, `BR-005`
- **Status:** **Implemented & Tested — Duplicate Rule Pending Business Approval**
- **Requirements:**
  - Accept IBM Telco CamelCase headers or internal snake_case headers; reject missing required columns and duplicate mapped headers.
  - Validate `senior_citizen` (`0`/`1`), `tenure` (integer `>= 0`), `monthly_charges` (finite `>= 0`), `total_charges` (finite `>= 0`; blank mapped to `0.0` **only** when `tenure == 0`, rejected when `tenure > 0`), and all 15 categorical columns against approved value sets.
  - Exclude `Churn` target column if present in an uploaded file; never feed target or `customer_reference` into the model.
  - **Duplicate handling *(Pending Business Approval)*:** Retain the **first occurrence** of a repeated `customer_reference` within the same upload; exclude and report subsequent duplicates without silently dropping or modifying identifiers.
  - Return `total_records`, `valid_records`, `invalid_records`, `duplicate_count`, `duplicate_references`, `duplicate_rule_status`, `validation_errors`, and `upload_status` (`VALIDATED` or `VALIDATION_FAILED`).
- **Test References:** `TC-035`, `test_upload.py`, `test_ml_pipeline.py`.

### FR-005: Single Customer Prediction
- **BRD Mapping:** `BR-006`, `BR-010`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Accept one customer record (snake_case or IBM CamelCase) at `POST /predict/single` with optional query params `include_explanation` (default `true`) and `top_k` (`1`–`19`, default `5`).
  - Require `customer_reference` (or `customerID`); validate features, apply saved preprocessing pipeline + ML model, persist `customer_data` and `prediction_history` (`batch_id = NULL`) atomically.
  - Return prediction ID, customer ID/reference, internal class, display label, probability, risk category, risk threshold metadata, SHAP explanation (when enabled), model name/version, and timestamp.
- **Test References:** `TC-007`, `TC-008`, `test_predictions.py`, `test_ml_pipeline.py`, `PT-003`.

### FR-006: Batch Customer Prediction
- **BRD Mapping:** `BR-006`, `BR-011`
- **Status:** **Implemented & Tested — Partial Batch Rule Pending Business Approval**
- **Requirements:**
  - Execute batch prediction via `POST /predict/batch` using `upload_id` (`>= 1`), `include_explanation`, and `top_k` (`1`–`19`).
  - Enforce ownership: Retention Employees may process only their own uploads (`403` otherwise); Managers may process any valid upload.
  - Reject already-processed (`COMPLETED`, `PARTIAL_SUCCESS`, `FAILED`) or all-invalid (`VALIDATION_FAILED` / `valid_records == 0`) uploads.
  - **Partial-safe processing:** Valid rows proceed when other rows fail validation/duplicates; bulk prediction falls back to per-row prediction on bulk error.
  - Persist all valid rows inside one outer SQLite `BEGIN IMMEDIATE` transaction with per-row `SAVEPOINT` isolation (preserving durability and per-row error isolation without WAL mode).
  - Always delete the temporary staged file inside a `finally` block (even on exceptions). Abandoned files older than `STAGED_FILE_TTL_MINUTES` (default `60`) are cleaned up on FastAPI startup.
  - Track both validation equation (`total = valid + invalid`) and final equation (`total = successful + failed`).
- **Test References:** `TC-009`, `TC-036`, `TC-037`, `test_predictions.py`, `test_permissions.py`, `PT-004`.

### FR-007: Churn Probability and Risk Classification
- **BRD Mapping:** `BR-007`, `BR-008`
- **Status:** **Implemented & Tested — Risk Thresholds Pending Business Approval**
- **Requirements:**
  - Output calibrated churn probability in `[0, 1]` (displayed as `0.00%`–`100.00%`).
  - Map internal model class consistently across APIs, history, and UI: `Yes` → **`Churn`**, `No` → **`No Churn`**.
  - Classify probability into **`Low`**, **`Medium`**, or **`High`** risk using configurable `RISK_THRESHOLD_LOW` (`0.33`) and `RISK_THRESHOLD_HIGH` (`0.66`) — explicitly flagged **`Pending Business Approval`** in API responses and UI.
- **Test References:** `test_database.py`, `test_ml_pipeline.py`, `test_predictions.py`.

### FR-008: Prediction Explainability (SHAP)
- **BRD Mapping:** `BR-009`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Compute top-`k` SHAP contributing factors using `LinearExplainer` (for Logistic Regression, with saved background sample) or `TreeExplainer` (for Random Forest / XGBoost).
  - For each factor, return humanized `feature`, `encoded_feature`, raw `value`, signed `shap_value`, and `direction` (`increases_churn_risk`, `decreases_churn_risk`, `neutral`).
  - Always include and display the **non-causal disclaimer** stating factors reflect model contributions, not causal proof.
- **Test References:** `TC-010`, `test_ml_pipeline.py`, `test_predictions.py`.

### FR-009: Manager Dashboard
- **BRD Mapping:** `BR-012`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Expose Manager-only `GET /dashboard/summary` returning total customers, distinct customer references, total predictions, churn/no-churn counts and rate/percentage, `Low`/`Medium`/`High` risk counts (with threshold bounds & pending status), upload summary counts, recent 10 predictions, and selected model offline snapshot.
  - Display clear empty-state messaging when no records exist.
- **Test References:** `TC-011`, `test_predictions.py`, `PT-002`.

### FR-010: Customer Churn Analytics
- **BRD Mapping:** `BR-013`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Embedded inside `GET /dashboard/summary -> analytics`: churn distribution, breakdowns by `contract`, `tenure` buckets (`0-12`, `13-24`, `25-48`, `49+ months`), `internet_service`, and `payment_method`, top aggregated SHAP factors (with non-causal disclaimer), and daily `churn_trends`.
- **Test References:** `test_predictions.py`, `test_frontend.py`.

### FR-011: Prediction History
- **BRD Mapping:** `BR-014`, `BR-016`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Expose `GET /predictions/history` with parameterized SQL filtering (`customer_reference`, `risk_category`, `batch_id`, Manager-only `user_id`) and pagination (`limit` `1`–`500`, `offset` `>= 0`).
  - Managers view application-wide records (including `user_id` and `user_full_name`); Retention Employees view **only their own** records (`403` when requesting another user's `user_id`).
- **Test References:** `TC-012`, `test_database.py`, `test_permissions.py`.

### FR-012: Model Performance Reporting
- **BRD Mapping:** `BR-015`
- **Status:** **Implemented & Tested — ML Acceptance Targets Pending Business Approval**
- **Requirements:**
  - Expose Manager-only read-only `GET /model/metrics` returning stored offline metrics from `model_metrics` (no retraining): model name/version, accuracy, precision, recall, F1-score, ROC-AUC, 2×2 confusion matrix, evaluation dataset/method/date, and `is_selected` flag.
  - Clearly distinguish offline evaluation metrics from live predicted churn rates and display `ml_acceptance_thresholds_status: "Pending Business Approval"`.
- **Test References:** `TC-013`, `test_ml_pipeline.py`, `test_predictions.py`.

### FR-013: Error Handling
- **BRD Mapping:** Derived / TDD §11.4, §15.6
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Return sanitized HTTP error JSON (`{"detail": "..."}` or FastAPI validation error arrays) with no tracebacks, SQL text, local file paths, passwords, or JWTs.
  - Handle auth failures (`401`), permission denials (`403`), missing resources (`404`), validation errors (`400`/`422`), unexpected DB/server failures (`500`), and network/timeout errors cleanly in both UIs.
- **Test References:** `TC-014`, `TC-034`, `test_permissions.py`, `test_frontend.py`.

### FR-014: User Administration & Audit Logging
- **BRD Mapping:** `BR-017`–`BR-021`
- **Status:** **Implemented & Tested (PASS)**
- **Requirements:**
  - Manager-only endpoints: `GET /users`, `POST /users` (`201 Created`), `PATCH /users/{user_id}`, `PATCH /users/{user_id}/deactivate`, `GET /users/audit-logs`.
  - Support case-insensitive unique email and optional unique username (`PATCH` preserves omitted vs explicit `username: null` clearing semantics).
  - Support Manager-controlled password reset in backend (`PATCH /users/{user_id}` with `password`; *intentionally omitted from the React Edit User UI in current release*).
  - Enforce password policy (`PASSWORD_MIN_LENGTH`, default `12`, upper/lower/digit/special) and Argon2 hashing.
  - Enforce Manager safety rules: block self-deactivation, block deactivation or demotion of the last active `MANAGER`.
  - Write transactional audit log entries (`CREATE_USER`, `UPDATE_USER`, `ROLE_CHANGE`, `PASSWORD_RESET`, `DEACTIVATE_USER`) atomically with every mutation; recursively reject forbidden secret keys (`password`, `password_hash`, `token`, `jwt`, `secret`, `jti`, etc.).
  - Never expose `password_hash` in API responses or UIs.
  - Provide one-time CLI initial Manager bootstrap (`backend/bootstrap_manager.py`) using `BEGIN IMMEDIATE` and permanently disabling once any `MANAGER` row exists (active or deactivated).
- **Test References:** `TC-015`–`TC-024`, `TC-027`–`TC-029`, `TC-038`, `test_auth.py`, `test_users.py`, `test_audit_logs.py`.

### Optional Extensions (Added Beyond Original FRD V1.2)

| Extension ID | Description | Status |
| :--- | :--- | :--- |
| `EXT-REACT-01` | Primary React + TypeScript + Vite SPA covering Login, role-based layout/navigation, 6 Manager pages, and 6 Employee pages (preserving legacy Streamlit UI). | **Implemented & Build Verified — Live Browser UAT Pending** |
| `EXT-OLLAMA-01` | Optional isolated local Ollama LLM proxy (`/ai/status`, `/ai/explain`, `/ai/batch-summary`, `/ai/manager-summary`) with loopback guard, `llama3.2:3b` → `llama3.2:1b` fallback, non-PII prompts, and informational-only disclaimers. | **Implemented & Mock-Test Verified — Live Generation Pending** |

---

## 8. Role-Based Access and Permission Matrix

| Capability / API | `MANAGER` | `RETENTION_EMPLOYEE` | Notes |
| :--- | :---: | :---: | :--- |
| `POST /auth/login` | Public | Public | Active accounts only |
| `POST /auth/logout` | Yes | Yes | Authenticated users |
| `POST /customers/upload` | Yes (API & Streamlit) | Yes | React UI restricts `/employee/upload` to `RETENTION_EMPLOYEE` |
| `POST /predict/single` | Yes (API & Streamlit) | Yes | React UI restricts `/employee/predict-single` to `RETENTION_EMPLOYEE` |
| `POST /predict/batch` | Yes (any upload) | Yes (own uploads only) | React UI restricts `/employee/predict-batch` to `RETENTION_EMPLOYEE` |
| `GET /predictions/history` | Yes (app-wide + `user_id` filter) | Yes (own records only; `403` cross-user) | Enforced by SQLite query & backend guard |
| `GET /dashboard/summary` | Yes | **No (`403`)** | Manager only |
| `GET /model/metrics` | Yes | **No (`403`)** | Manager only |
| `GET / POST / PATCH /users*` | Yes | **No (`403`)** | Manager only |
| `GET /users/audit-logs` | Yes | **No (`403`)** | Manager only |
| `GET /ai/status`, `POST /ai/explain`, `POST /ai/batch-summary` | Yes | Yes | Informational local Ollama only |
| `POST /ai/manager-summary` | Yes | **No (`403`)** | Reads authorized dashboard KPIs server-side |

*(Note: Frontend role checks improve navigation UX only. FastAPI is the authoritative authorization control on every request.)*

---

## 9. Detailed User Workflows

### 9.1 Login, Protected Access & Logout
1. User opens `/login`, submits email/username + password (`POST /auth/login`).
2. FastAPI validates active user + Argon2 hash, returns signed JWT + public user profile (`user_id`, `full_name`, `username`, `email`, `role`, `role_display`, status).
3. Client stores JWT strictly in memory (`api.ts` module state in React; `st.session_state` in Streamlit).
4. Protected requests send `Authorization: Bearer <token>`; FastAPI checks signature, algorithm, expiry, `jti` revocation, and live DB `is_active` + `role`.
5. On HTTP `401` on protected endpoints, React clears in-memory auth state and redirects to `/login` with a session-expired notice.
6. On Logout, client calls `POST /auth/logout`, confirms `revoked === true` before claiming server-side revocation (otherwise shows warning), clears local state in `finally`, and returns to `/login`.

### 9.2 Upload & Batch Churn Prediction
1. User uploads `.csv` or `.xlsx` via `POST /customers/upload` (`/employee/upload`).
2. Backend checks size (`<= 10 MB`), format, row count (`<= 10,000`), required headers, value types/categories, blank `TotalCharges`, and in-upload duplicates.
3. If `valid_records > 0`, file is staged temporarily and `upload_status = VALIDATED` with returned `upload_id`. If `valid_records == 0`, `upload_status = VALIDATION_FAILED` and no file is staged.
4. User submits `upload_id` on `/employee/predict-batch` (`POST /predict/batch`) — predictions are **never** triggered automatically on upload.
5. Backend verifies ownership, loads staged file, runs bulk ML/SHAP inference (with per-row fallback on bulk error), persists inside one `BEGIN IMMEDIATE` transaction with per-row `SAVEPOINT`, updates `upload_history`, and deletes staged file in `finally`.
6. User inspects paginated results (`/employee/results`) and SHAP explanations (`/employee/explanations`).

### 9.3 Single Customer Prediction
1. User enters `customer_reference` + 19 Telco features on `/employee/predict-single`, selects `include_explanation` and `top_k`.
2. Frontend validates required fields and the `TotalCharges`/`tenure == 0` rule; backend re-validates authoritatively.
3. FastAPI predicts, computes SHAP factors, saves `customer_data` + `prediction_history` atomically, and returns results.
4. User may optionally request a plain-English local AI explanation (`POST /ai/explain`).

### 9.4 Manager User Administration & Audit Review
1. Initial `MANAGER` is provisioned once via `backend/bootstrap_manager.py` CLI.
2. Manager views users (`GET /users`), creates accounts (`POST /users`), edits profile/role (`PATCH /users/{user_id}`), or deactivates accounts (`PATCH /users/{user_id}/deactivate`, with confirmation dialog in React).
3. Each mutation and its non-sensitive `user_audit_logs` record commit atomically; role changes and deactivations take effect on the target user's next protected request.
4. Manager reviews filtered/paginated audit records (`GET /users/audit-logs`).

---

## 10. Screen and Page Functional Specifications

| Functional Screen | React Route (Primary UI) | Streamlit Legacy Screen | Authorized Role (React) | Backend Endpoint(s) |
| :--- | :--- | :--- | :--- | :--- |
| Login | `/login` | Login | Public-only | `POST /auth/login` |
| Manager Dashboard | `/manager/dashboard` | Dashboard | `MANAGER` | `GET /dashboard/summary` |
| Reports & Analytics | `/manager/reports` | Analytics | `MANAGER` | `GET /dashboard/summary`, `GET /model/metrics`, `POST /ai/manager-summary` |
| Model Performance | `/manager/model-metrics` | Model Performance | `MANAGER` | `GET /model/metrics` |
| Manager Prediction History | `/manager/predictions` | Prediction History | `MANAGER` | `GET /predictions/history` |
| User Administration | `/manager/users` | User Administration | `MANAGER` | `GET/POST /users`, `PATCH /users/{id}`, `PATCH /users/{id}/deactivate` |
| Audit Records | `/manager/audit-logs` | Audit Records | `MANAGER` | `GET /users/audit-logs` |
| Customer Upload | `/employee/upload` | Customer Upload | `RETENTION_EMPLOYEE` | `POST /customers/upload` |
| Single Prediction | `/employee/predict-single` | Single Prediction | `RETENTION_EMPLOYEE` | `POST /predict/single`, `POST /ai/explain` |
| Batch Prediction | `/employee/predict-batch` | Batch Prediction | `RETENTION_EMPLOYEE` | `POST /predict/batch`, `POST /ai/batch-summary` |
| Prediction Results | `/employee/results` | Prediction Results | `RETENTION_EMPLOYEE` | In-memory session results |
| SHAP Explanations | `/employee/explanations` | Prediction Results (panel) | `RETENTION_EMPLOYEE` | Backend SHAP JSON, `POST /ai/explain` |
| Own Prediction History | `/employee/predictions` | Own Prediction History | `RETENTION_EMPLOYEE` | `GET /predictions/history` |
| Access Denied / Not Found | Guard / `*` | Permission error banner | Any | N/A |

---

## 11. Input and Output Requirements

### 11.1 Customer Input Fields (1 Identifier + 19 Predictive Features)
- **Identifier (excluded from ML features):** `customer_reference` (alias `customerID`).
- **Numeric / Binary:** `senior_citizen` (`0`/`1`), `tenure` (non-negative integer), `monthly_charges` (`>= 0.0`), `total_charges` (`>= 0.0`; blank allowed only if `tenure == 0`).
- **Categorical (15 features):** `gender`, `partner`, `dependents`, `phone_service`, `multiple_lines`, `internet_service`, `online_security`, `online_backup`, `device_protection`, `tech_support`, `streaming_tv`, `streaming_movies`, `contract`, `paperless_billing`, `payment_method`.
- **Target (training only; ignored/excluded at prediction):** `churn` (`Churn`).

### 11.2 Prediction Output
`prediction_id`, `customer_id`, `customer_reference`, `predicted_class` (`Yes`/`No`), `predicted_label` (`Churn`/`No Churn`), `churn_probability` (`0`–`1`), `risk_category` (`Low`/`Medium`/`High`), `risk_thresholds` (`low_upper_bound`, `high_lower_bound`, `status`), `explanation` (`disclaimer`, `factors[]`), `model_name`, `model_version`, `batch_id` (`null` for single), `prediction_date`. *(Note: `GET /predictions/history` also includes `user_id` & `user_full_name`, omits `model_name` & `risk_thresholds`, and uses `[]` when no explanation is stored.)*

### 11.3 User Account Inputs & Outputs
- **Create:** `full_name`, `email`, optional `username`, `password`, `role`.
- **Update (`PATCH`):** optional `full_name`, `email`, `username` (omitted = unchanged, `null` = clear), `role`, `password` (API supports password reset; React Edit form omits it).
- **Public Output (`UserPublic`):** `user_id`, `full_name`, `username`, `email`, `role`, `role_display`, `is_active`, `account_status`, `created_at`, `updated_at`, `created_by`, `updated_by`. Never includes `password_hash`.

---

## 12. Data Validation Rules

| Field / Input | Validation Rule | Enforcement Layer |
| :--- | :--- | :--- |
| Upload format | `.csv` or `.xlsx` only | Frontend + Backend |
| Upload size | `<= 10 MB` (`10,485,760` bytes), non-empty | Frontend + Backend |
| Upload rows | `<= 10,000` rows | Backend (guidance shown in UI) |
| Required columns | `customer_reference` (`customerID`) + all 19 features; no duplicate mapped columns | Backend |
| `customer_reference` | Required, non-blank | Frontend + Backend |
| `senior_citizen` | Integer `0` or `1` | Frontend + Backend |
| `tenure` | Non-negative integer (`>= 0`) | Frontend + Backend |
| `monthly_charges` | Finite numeric `>= 0.0` | Frontend + Backend |
| `total_charges` | Finite numeric `>= 0.0`; blank → `0.0` **only** when `tenure == 0` | Frontend + Backend |
| 15 categorical fields | Exact match against approved IBM Telco value sets | Frontend dropdowns + Backend |
| In-upload duplicates | First occurrence kept; subsequent duplicates excluded & reported *(Pending Approval)* | Backend |
| `upload_id`, `batch_id`, `user_id`, `actor_user_id`, `target_user_id` | Positive integers (`>= 1`) | Frontend + Backend |
| `top_k` | Integer `1`–`19` (default `5`) | Frontend + Backend |
| `limit` / `offset` | `limit`: `1`–`500`; `offset`: `>= 0` | Backend |
| Email | Required, valid email format, case-insensitive unique | Frontend + Backend |
| Username | Optional, non-blank if provided, case-insensitive unique | Backend |
| Password | Configurable min length (default `12`), upper, lower, digit, special char | Backend |
| Role | `MANAGER` or `RETENTION_EMPLOYEE` | Backend (`CHECK` constraint + Pydantic) |

---

## 13. Prediction and Churn Risk Classification

| Internal Model Class | Application Display Label |
| :---: | :---: |
| `Yes` | `Churn` |
| `No` | `No Churn` |

| Risk Category | Current Configurable Default *(Pending Business Approval)* |
| :--- | :--- |
| `Low` | `churn_probability < 0.33` (`RISK_THRESHOLD_LOW`) |
| `Medium` | `0.33 <= churn_probability < 0.66` |
| `High` | `churn_probability >= 0.66` (`RISK_THRESHOLD_HIGH`) |

Offline model selection compares `LogisticRegression`, `RandomForest`, and `XGBoost` on an `80/20` stratified split (`random_state=42`) prioritizing **Recall**, with F1-score and ROC-AUC as tie-breakers. Current selected model: **`LogisticRegression v1.0.0`** (Recall `0.558824`, F1 `0.604046`, ROC-AUC `0.841957`, Accuracy `0.805536`, Precision `0.657233`).

---

## 14. SHAP Explainability Requirements

- Display `feature`, raw `value`, signed `shap_value`, and direction indicator (`increases_churn_risk` = red, `decreases_churn_risk` = green, `neutral` = slate).
- React renders diverging horizontal CSS bars directly from backend JSON without recalculating SHAP.
- Always accompany explanations with the backend's exact non-causal disclaimer:
  > *"These SHAP explanations describe how customer features contributed to the model's predicted churn score and do not establish proof of causation."*

---

## 15. Manager Dashboard and Analytics

Provided via `GET /dashboard/summary` and rendered on `/manager/dashboard` and `/manager/reports`:
- **KPIs:** total customers, distinct customer references, total predictions, churn count, no-churn count, churn rate / percentage.
- **Distributions:** churn vs no-churn counts; `Low`/`Medium`/`High` risk counts with threshold bounds and `Pending Business Approval` status.
- **Segment analytics:** contract type, tenure buckets, internet service, payment method.
- **Factors & trends:** aggregated top SHAP factors (with non-causal disclaimer) and daily churn prediction trends.
- **Operational snapshots:** upload status counts (`total`, `completed`, `partial_success`, `failed`, `validation_failed`), latest 10 predictions, and selected model offline metrics (explicitly distinct from live churn rates).

---

## 16. Prediction History and Reporting

- `GET /predictions/history` supports exact `customer_reference`, `risk_category`, `batch_id`, Manager-only `user_id`, and `limit`/`offset` pagination.
- Managers see `user_full_name` and `user_id` for each record and can inspect SHAP inline.
- Retention Employees see only their own records and can open SHAP in `/employee/explanations`.
- `/manager/reports` consolidates `GET /dashboard/summary` and `GET /model/metrics` via resilient partial loading (`Promise.allSettled`), separating live operational metrics from offline model evaluation metrics.

---

## 17. User Management and Audit Logs

- Account statuses: `Active` (`is_active = 1`) / `Inactive` (`is_active = 0`). No hard deletion of user accounts.
- Safety rules: no self-deactivation; no deactivation or role demotion of the last active `MANAGER`.
- Deactivation blocks future logins and rejects existing tokens on the next protected request.
- Audit log actions: `CREATE_USER`, `UPDATE_USER`, `ROLE_CHANGE`, `PASSWORD_RESET`, `DEACTIVATE_USER`.
- Audit records store `actor_user_id`, `target_user_id`, `action`, non-sensitive JSON `details`, and `action_timestamp`, never passwords, hashes, JWTs, or secrets.
- Audit viewing supports filtering by `action`, `actor_user_id`, `target_user_id`, and `limit`/`offset` pagination.

---

## 18. AI / Ollama Integration (Optional Informational Extension)

- **Status:** Optional extension (`EXT-OLLAMA-01`) — isolated from the ML prediction pipeline and SQLite writes.
- **Endpoints:** `GET /ai/status`, `POST /ai/explain`, `POST /ai/batch-summary` (both roles); `POST /ai/manager-summary` (`MANAGER` only).
- **Privacy & safety guardrails:**
  - Proxied strictly through FastAPI; React never calls Ollama directly.
  - Enforces loopback URL (`http://127.0.0.1:11434`) unless `OLLAMA_ALLOW_REMOTE=1`.
  - Primary model `llama3.2:3b`, automatic fallback to `llama3.2:1b` on HTTP `404` / model-not-found.
  - Prompts exclude customer identifiers, emails, names, and credentials.
  - Outputs carry `informational_only: true`, `generated_by: "ollama_local"`, and an explicit disclaimer.
  - Never modifies `predicted_class`, `churn_probability`, `risk_category`, thresholds, or database records.
  - Handles unavailable (`503`), timeout (`504`), and malformed responses (`502`) gracefully without affecting ML workflows.

---

## 19. Error Handling and Notifications

| Condition | HTTP Status | Client Behavior |
| :--- | :---: | :--- |
| Invalid credentials / bad or revoked token | `401` | Safe message; protected `401` clears auth state and redirects to `/login` |
| Deactivated user login / insufficient role / cross-user access | `403` | Safe permission error message; no sensitive details |
| Missing upload or user record | `404` | Safe not-found message |
| Invalid input, file format, size, row count, duplicate state, safety rule | `400` / `422` | Clear inline/banner validation error |
| Server / SQLite error | `500` | Sanitized generic message (no stack traces, SQL, or paths) |
| Ollama unavailable / malformed / timeout | `503` / `502` / `504` | Inline AI panel error; ML outputs remain valid |
| Network disconnect / client timeout | Client | Normalized `ApiError` message with Retry option |

All data-fetching views provide loading, error (+ Retry), empty (+ Refresh / Clear Filters), and mutation feedback states.

---

## 20. Non-Functional Requirements

| Category | Requirement / Current Implementation |
| :--- | :--- |
| **Usability & Accessibility** | Clean responsive layouts (`960px`, `900px`, `720px`, `640px`, `480px`), semantic labels, keyboard focus rings, `aria-live` alerts, `Escape` dismissal, `prefers-reduced-motion` support. |
| **Security** | Argon2 hashing, env-only JWT `HS256` secret (`>= 32` chars), `jti` revocation, parameterized SQL, FK enforcement, in-memory React tokens (no browser storage), non-sensitive audit logs. |
| **Reliability & Integrity** | Explicit SQLite transactions, `CHECK` constraints, single-selected model index, Option A `SAVEPOINT` batch processing, `finally` temp-file cleanup. |
| **Performance (Proposed Targets, Local Dev)** | `PT-001` Login `< 3s` (measured max `0.0658s`), `PT-002` Dashboard `< 5s` (max `0.2249s` at 10,006 rows), `PT-003` Single pred+SHAP `< 3s` (max `0.1279s`), `PT-004` Batch 10k rows `< 60s` (`2.0693s`), `PT-005` Upload 10k CSV/XLSX `< 15s` (max `0.2296s` CSV / `2.4192s` XLSX). Local measurements do not guarantee production SLAs. |
| **Maintainability** | Layered frontend (types → services → contexts → components → pages) and backend (routes → services → DB/ML/Ollama); automated pytest suite. |

---

## 21. Acceptance Criteria and Test References

- **Original FRD scenarios:** `TC-001`–`TC-039` (authentication, RBAC, uploads, single/batch predictions, SHAP, dashboard, history, model metrics, DB errors, user administration, audit logs, token expiry/revocation, logout failure, duplicates, partial batches, initial Manager bootstrap, next-request role change).
- **Latest verified automated backend test suite:** `05_Project_Source_Code\.venv\Scripts\python.exe -m pytest 04_Testing -v` → **`73 passed, 0 failed, 0 skipped, 2 non-blocking warnings`** (`57.76s`, isolated temporary SQLite databases, including 6 mocked tests in `test_ollama_integration.py`).
- **React frontend verification:** `npm run build` (`tsc -b && vite build`) **passed** (`0` errors); `npm run lint` (`oxlint`) **passed** (`0` errors, `2` non-blocking Fast Refresh context warnings).
- **Not yet verified:** automated React unit/E2E tests, live browser walkthrough of React pages, and live end-to-end Ollama `/api/generate` text generation (`check_ollama_status()` reachability was verified with `llama3.2:3b`).

---

## 22. Business Rules, Assumptions and Constraints

- **Business rules:**
  - Human employees remain final decision-makers (decision-support only).
  - Internal `Yes`/`No` classes map to `Churn`/`No Churn`.
  - Risk tiers (`Low`/`Medium`/`High`) use configurable cutoffs pending approval.
  - First occurrence of duplicate `customer_reference` within one upload is kept; subsequent duplicates excluded *(pending approval)*.
  - Valid records proceed in partial batches *(pending approval)*.
  - No self-deactivation and no removal/demotion of the last active `MANAGER`.
- **Assumptions & constraints:**
  - Local Windows laptop V1.0 execution using SQLite and loopback HTTP (`127.0.0.1`).
  - Public IBM Telco Customer Churn dataset (`7,043` rows) used for development/evaluation.
  - No automatic DB record purging until a data retention policy is approved.
  - Vite dev proxy serves `/api` locally; non-local deployment requires reverse proxy/CORS and HTTPS/TLS.
  - SQLite concurrency is suited for low-concurrency local use; multi-user production requires PostgreSQL/client-server RDBMS.

---

## 23. Requirements Traceability Matrix

| BRD ID | FRD ID | Module / Endpoint | Test Suite Reference | Current Status |
| :--- | :--- | :--- | :--- | :--- |
| `BR-001`, `BR-018` | `FR-001` | `POST /auth/login`, `POST /auth/logout` | `TC-001`, `002`, `021`, `030`–`034`; `test_auth.py`, `test_users.py` | Implemented & Tested (PASS) |
| `BR-002`, `BR-016` | `FR-002` | `backend/dependencies.py`, all protected routes | `TC-003`, `022`, `023`, `028`, `029`, `039`; `test_permissions.py` | Implemented & Tested (PASS) |
| `BR-003` | `FR-003` | `POST /customers/upload` | `TC-004`–`006`, `025`, `026`; `test_upload.py`, `PT-005` | Implemented & Tested (PASS) |
| `BR-004`, `BR-005` | `FR-004` | `upload_service.py`, `ml/preprocess.py` | `TC-035`; `test_upload.py`, `test_ml_pipeline.py` | Implemented & Tested — Pending Approval |
| `BR-006`, `BR-010` | `FR-005` | `POST /predict/single` | `TC-007`, `008`; `test_predictions.py`, `PT-003` | Implemented & Tested (PASS) |
| `BR-006`, `BR-011` | `FR-006` | `POST /predict/batch` | `TC-009`, `036`, `037`; `test_predictions.py`, `test_permissions.py`, `PT-004` | Implemented & Tested — Pending Approval |
| `BR-007`, `BR-008` | `FR-007` | `database/models.py`, `ml/predict.py` | `test_database.py`, `test_ml_pipeline.py` | Implemented & Tested — Pending Approval |
| `BR-009` | `FR-008` | `ml/explainability.py` | `TC-010`; `test_ml_pipeline.py`, `test_predictions.py` | Implemented & Tested (PASS) |
| `BR-012` | `FR-009` | `GET /dashboard/summary` | `TC-011`; `test_predictions.py`, `PT-002` | Implemented & Tested (PASS) |
| `BR-013` | `FR-010` | `GET /dashboard/summary -> analytics` | `test_predictions.py`, `test_frontend.py` | Implemented & Tested (PASS) |
| `BR-014`, `BR-016` | `FR-011` | `GET /predictions/history` | `TC-012`; `test_permissions.py`, `test_database.py` | Implemented & Tested (PASS) |
| `BR-015` | `FR-012` | `GET /model/metrics` | `TC-013`; `test_ml_pipeline.py`, `test_predictions.py` | Implemented & Tested — Pending Approval |
| Derived | `FR-013` | Global & route error handlers | `TC-014`, `034`; `test_permissions.py`, `test_frontend.py` | Implemented & Tested (PASS) |
| `BR-017`–`BR-021` | `FR-014` | `/users*`, `bootstrap_manager.py`, `audit_service.py` | `TC-015`–`024`, `027`–`029`, `038`; `test_users.py`, `test_audit_logs.py` | Implemented & Tested (PASS) |
| Upgrade | `EXT-REACT-01` | `frontend_react/src/` | `npm run build`, `npm run lint`, security scan | Build Verified — Live UAT Pending |
| Upgrade | `EXT-OLLAMA-01` | `/ai/*`, `ollama_service.py`, `AiInsightPanel.tsx` | `test_ollama_integration.py` (6/6) | Mock-Test Verified — Live Generation Pending |

See `04_Testing/Requirements_Traceability_Matrix.md` for full row-level details.

---

## 24. Pending Decisions and Approvals

1. Formal sign-off on `BRD V1.1`, `FRD V1.2` / `1.3-md`, and `TDD V1.4`.
2. Approved numerical cutoffs for `Low`, `Medium`, and `High` risk tiers (`0.33`/`0.66` dev defaults only).
3. Quantitative ML model acceptance targets (Recall, F1, ROC-AUC, precision floors).
4. Customer data retention, archiving, and deletion policy.
5. Formal approval of the first-occurrence duplicate `customer_reference` rule.
6. Formal approval of partial batch-processing behavior.
7. Decision on whether `MANAGER` accounts should also access `/employee/*` pages in React (for parity with FastAPI & Streamlit).
8. Formal documentation/approval of `EXT-REACT-01` and `EXT-OLLAMA-01` extensions.
9. Upstream dataset license verification (`IBM/telco-customer-churn-on-icp4d`) and public-use permission for any third-party branding assets.
10. Production deployment requirements (RDBMS, HTTPS/TLS, backups, rate limiting, secret management, CI/CD).

---

## 25. Glossary

| Term | Definition |
| :--- | :--- |
| **Argon2** | Memory-hard password hashing algorithm used to store user passwords securely. |
| **Churn** | Discontinuation of a customer's telecommunications subscription (internal class `Yes`, display label `Churn`). |
| **Decision Support** | System providing analytical evidence to assist human staff without executing automated business actions. |
| **`jti`** | Unique JWT ID claim stored in `revoked_tokens` on logout so raw tokens are never persisted. |
| **JWT (`HS256`)** | JSON Web Token signed with HMAC-SHA256 using an external environment secret. |
| **Ollama** | Local LLM runtime invoked optionally via FastAPI over loopback HTTP for plain-English informational summaries. |
| **RBAC** | Role-Based Access Control restricting endpoints and data by `MANAGER` or `RETENTION_EMPLOYEE`. |
| **`SAVEPOINT`** | Nested SQLite transaction checkpoint enabling per-row rollback inside a single outer batch transaction. |
| **SHAP** | SHapley Additive exPlanations quantifying each feature's contribution to an ML model's score (non-causal). |
| **Staging File** | Temporary uploaded CSV/XLSX stored in `data/_staging/` only until batch prediction finishes or TTL expires. |
