# Technical Design Document (TDD)

## AI-Powered Customer Churn Prediction & Retention System

> **Public Documentation Notice:** This Markdown TDD consolidates `Customer_Churn_Prediction_TDD_V1.4.docx` (Final Review Draft – Pending Formal Approval) and aligns it directly with the implemented source code: React + TypeScript + Vite SPA, legacy Streamlit UI, FastAPI backend, SQLite database, Scikit-learn/XGBoost/SHAP ML pipeline, and optional isolated local Ollama LLM proxy. Personal names, emails, signatures, local computer paths, live database records, secrets, and restricted third-party branding assets are intentionally excluded.

---

## 1. Document Control and Version History

| Field | Value |
| :--- | :--- |
| **Document Title** | Technical Design Document (TDD) |
| **Project** | AI-Powered Customer Churn Prediction & Retention System |
| **Document Version** | `1.5-md` (consolidated from TDD `V1.4` + implemented React/Ollama/Option A updates) |
| **Document Status** | Final Review Draft — **Pending Formal Stakeholder Approval** |
| **Reference Documents** | BRD `V1.1`, FRD `V1.2` / `02_FRD/Customer_Churn_Prediction_FRD.md` (`1.3-md`), `04_Testing/Requirements_Traceability_Matrix.md` |
| **Document Date** | 2026-12-24 |

### Version History

| Version | Date | Summary | Status |
| :--- | :--- | :--- | :--- |
| `1.1` | — | Initial technical design draft. | Superseded |
| `1.4` | 2026-12-23 | Complete V1.0 technical baseline: 7-table SQLite schema, Argon2 + JWT `HS256` + `jti` revocation, 13 TDD §11.2 FastAPI routes, ML/SHAP pipeline, Streamlit UI, `TDD-TC-001`–`028`. | Final Review Draft |
| `1.5-md` | 2026-12-24 | Public Markdown edition aligned to implemented code: documents Option A batch `SAVEPOINT` optimization (`PT-004`: `244.71s` → `2.07s`), React + TypeScript + Vite SPA (`frontend_react/`), isolated Ollama `/ai/*` proxy (`4` extension routes), and verified `73 passed` pytest results. | Draft for Review |

### Approval Sign-Off (Pending)

| Role | Status | Name / Signature | Date |
| :--- | :---: | :---: | :---: |
| Technical Architect / Lead | Pending | [Pending Assignment] | [TBD] |
| Development Lead | Pending | [Pending Assignment] | [TBD] |
| Project Manager | Pending | [Pending Assignment] | [TBD] |
| Business Sponsor | Pending | [Pending Assignment] | [TBD] |

---

## 2. Introduction and Purpose

This TDD defines the system architecture, database schema, security design, machine learning pipeline, SHAP explainability implementation, upload/prediction processing flows, REST API contracts, React SPA architecture, optional local Ollama proxy, deployment setup, and verification evidence for the AI-Powered Customer Churn Prediction & Retention System.

**Decision-support boundary:** The system generates churn probabilities, risk tiers, non-causal SHAP contributing factors, and optional informational AI summaries. It does **not** perform automated cancellations, outreach, offers, or retention campaign execution.

---

## 3. System Architecture Overview

```mermaid
flowchart LR
    subgraph Clients["Frontend Clients"]
        REACT["React + TypeScript + Vite SPA<br/>(frontend_react/, :5173 dev)"]
        ST["Legacy Streamlit UI<br/>(frontend/, :8501)"]
    end

    subgraph DevProxy["Dev Proxy"]
        VITE["Vite Proxy<br/>/api -> 127.0.0.1:8000"]
    end

    subgraph API["FastAPI Backend (backend/, :8000)"]
        APP["main.py (17 routes)<br/>lifespan: init_db + staging cleanup"]
        AUTH["dependencies.py<br/>JWT HS256 -> jti -> live DB role/active"]
        SVC["Services Layer<br/>user, audit, upload, prediction, ollama"]
    end

    subgraph Persistence["Local Persistence & ML"]
        DB[("SQLite<br/>7 tables, FK=ON<br/>explicit transactions")]
        STAGE["data/_staging/<br/>(temp, deleted in finally)"]
        ML["ml/ + saved_models/<br/>Joblib bundle + SHAP"]
    end

    subgraph LLM["Optional Local LLM"]
        OLLAMA["Ollama (Loopback)<br/>127.0.0.1:11434<br/>llama3.2:3b / llama3.2:1b"]
    end

    REACT -->|"/api/* JSON"| VITE --> APP
    ST -->|"HTTP JSON"| APP
    APP --> AUTH --> SVC
    SVC --> DB
    SVC --> STAGE
    SVC --> ML
    SVC -->|"httpx (non-PII)"| OLLAMA
```

---

## 4. Architecture Components and Responsibilities

| Component | Directory / Entry Point | Responsibility |
| :--- | :--- | :--- |
| **React Primary UI** | `05_Project_Source_Code/frontend_react/` | TypeScript SPA handling login, in-memory JWT lifecycle, role-based navigation, Manager dashboards/admin, Employee upload/prediction/SHAP workflows, and optional AI insight panels. |
| **Streamlit Legacy UI** | `05_Project_Source_Code/frontend/` | Original Python UI (`app.py`, `views.py`, `session.py`, `api_client.py`) covering core workflows via FastAPI REST only. |
| **FastAPI Backend** | `05_Project_Source_Code/backend/` | Authoritative REST API (`main.py`, `routes/`, `services/`, `authentication.py`, `dependencies.py`, `bootstrap_manager.py`). |
| **SQLite Database Layer** | `05_Project_Source_Code/database/` | Schema DDL (`schema.sql`), connection/transaction helper (`db_connection.py`), dataclasses/enums (`models.py`). |
| **ML & SHAP Layer** | `05_Project_Source_Code/ml/` | Preprocessing, model training/selection, inference, risk classification, and SHAP factor generation. |
| **Local Ollama Proxy** | `backend/services/ollama_service.py`, `backend/routes/ai.py` | Isolated loopback-only LLM proxy for informational explanations and summaries; zero DB writes, zero ML mutations. |

---

## 5. Technology Stack

| Layer | Technologies & Verified Versions |
| :--- | :--- |
| Primary Frontend | React `19.3.1`, TypeScript `~7.1.2`, Vite `8.4.6`, Axios `1.23.0`, React Router `7.18.8`, `oxlint` `1.98.0`, vanilla CSS |
| Legacy Frontend | Python `3.12.0`, Streamlit `1.69.0`, `requests` `2.34.2` |
| Backend API | FastAPI `0.168.4`, Uvicorn `0.58.0`, Pydantic `2.14.4`, `python-multipart` `0.0.37`, `httpx` `0.29.0`, `python-dotenv` `1.2.4` *(installed; not auto-invoked)* |
| Security | `argon2-cffi` `25.1.0` (Argon2), `PyJWT` `2.15.1` (`HS256`) |
| Database | SQLite via Python stdlib `sqlite3` |
| Data & ML | `pandas` `2.3.3`, `numpy` `2.2.6`, `openpyxl` `3.1.5`, `scikit-learn` `1.10.0`, `xgboost` `2.1.4`, `shap` `0.54.1`, `joblib` `1.6.0` |
| Local AI (Optional) | Ollama loopback HTTP API (`llama3.2:3b` primary, `llama3.2:1b` fallback) |
| Testing | `pytest` `8.4.2`, `httpx` (`TestClient`), isolated temp SQLite DBs |

---

## 6. Project Directory Structure

```text
Customer_Churn_Prediction_Project/
├── .gitignore
├── README.md
├── 01_BRD/                         # BRD V1.1 (.docx, gitignored)
├── 02_FRD/                         # FRD V1.2 (.docx, gitignored) + Customer_Churn_Prediction_FRD.md
├── 03_Technical_Design/            # TDD V1.4 (.docx, gitignored) + Customer_Churn_Prediction_TDD.md
├── 04_Testing/                     # 11 pytest modules + Requirements_Traceability_Matrix.md
├── 05_Project_Source_Code/
│   ├── backend/
│   │   ├── authentication.py       # Argon2, JWT HS256, policy, jti revocation
│   │   ├── bootstrap_manager.py    # One-time CLI initial Manager setup
│   │   ├── dependencies.py         # Auth, revocation, live role/active checks
│   │   ├── main.py                 # App factory, lifespan, router registration
│   │   ├── routes/                 # auth, audit_logs, users, customers, predictions, dashboard, model, ai
│   │   └── services/               # audit, user, upload, prediction, ollama
│   ├── data/
│   │   ├── DATASET_SOURCE.md       # IBM Telco provenance & checksum
│   │   └── _staging/               # Temporary uploads (gitignored)
│   ├── database/                   # schema.sql, db_connection.py, models.py (live .db gitignored)
│   ├── frontend/                   # Legacy Streamlit UI
│   ├── frontend_react/             # React + TypeScript + Vite SPA
│   ├── ml/                         # preprocess.py, train_model.py, predict.py, explainability.py
│   ├── saved_models/               # Local target for joblib bundle (gitignored)
│   ├── README.md
│   └── requirements.txt
└── 06_Presentation/                # Empty placeholder folder
```

---

## 7. Database Design and Entity Relationships

SQLite is opened via `db_connection.py` with `isolation_level=None`, `row_factory=sqlite3.Row`, `PRAGMA foreign_keys = ON;`, `PRAGMA busy_timeout = 5000;`, and `timeout=30.0`. Explicit `transaction(conn, immediate=...)` manages `BEGIN` / `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK`.

### 7.1 Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ customer_data : "uploaded_by"
    users ||--o{ upload_history : "user_id"
    users ||--o{ prediction_history : "user_id"
    users ||--o{ user_audit_logs : "actor_user_id / target_user_id"
    users ||--o{ revoked_tokens : "user_id"
    customer_data ||--o{ prediction_history : "customer_id"
    upload_history ||--o{ prediction_history : "batch_id (nullable)"
    model_metrics
```

### 7.2 Tables & Key Constraints (`database/schema.sql`)

| Table | Primary Key | Foreign Keys | Key Constraints & Indexes |
| :--- | :--- | :--- | :--- |
| `users` | `user_id` | `created_by`, `updated_by` → `users` | `role IN ('MANAGER','RETENTION_EMPLOYEE')`, `is_active IN (0,1)`, case-insensitive unique indexes on `LOWER(email)` and `LOWER(username) WHERE username IS NOT NULL`. |
| `customer_data` | `customer_id` | `uploaded_by` → `users` | Non-blank `customer_reference` (not PK — allows repeat events across uploads), `senior_citizen IN (0,1)`, `tenure >= 0`, charges `>= 0.0`. Indexed on `customer_reference`, `uploaded_by`. |
| `upload_history` | `upload_id` | `user_id` → `users` | `file_format IN ('CSV','XLSX')`, `upload_status IN ('UPLOADED','VALIDATED','VALIDATION_FAILED','COMPLETED','PARTIAL_SUCCESS','FAILED')`, `CHECK (total_records = valid_records + invalid_records)`, final-status `CHECK (total_records = successful_records + failed_records)`. |
| `prediction_history` | `prediction_id` | `customer_id`, `user_id`, nullable `batch_id` | `predicted_class IN ('Yes','No')`, `churn_probability` in `[0,1]`, `risk_category IN ('Low','Medium','High')`, JSON `explanation`, indexed on `customer_id`, `user_id`, `batch_id`, `customer_reference`, `prediction_date`. |
| `model_metrics` | `metric_id` | *(standalone)* | Metrics in `[0,1]`, partial unique index `idx_model_metrics_single_selected` enforcing at most one `is_selected = 1` row. |
| `user_audit_logs` | `audit_id` | `actor_user_id`, `target_user_id` → `users` | `action IN ('CREATE_USER','UPDATE_USER','ROLE_CHANGE','PASSWORD_RESET','DEACTIVATE_USER')`, JSON `details` (no secrets). Indexed on `actor_user_id`, `target_user_id`, `action_timestamp`. |
| `revoked_tokens` | `revocation_id` | `user_id` → `users` | Unique `token_id` (`jti` only — raw JWT never stored), `revoked_at`, `expires_at`. Indexed on `user_id`, `expires_at`. |

---

## 8. Authentication, Authorization and Security

### 8.1 Password & Token Lifecycle (`backend/authentication.py`)
- **Password hashing:** Argon2 via `argon2.PasswordHasher()`.
- **Password policy:** Configurable via `PASSWORD_MIN_LENGTH` (default `12`, minimum `8`), requiring uppercase, lowercase, digit, and special character.
- **JWT creation:** `HS256` signed strictly with `JWT_SECRET_KEY` (env var, minimum `32` chars, **no hardcoded fallback**). Claims: `sub` (string `user_id`), `jti` (`uuid4().hex`), `iat`, `exp` (`JWT_EXPIRE_MINUTES`, default `30`), plus optional `iss` / `aud`.
- **JWT verification:** Rejects mismatched header `alg`, invalid signatures, expired tokens, missing required claims, and malformed `sub`/`jti`.
- **Token revocation:** `POST /auth/logout` stores `jti` in `revoked_tokens` inside a `BEGIN IMMEDIATE` transaction. Duplicate revocation is idempotent; DB failure raises `TokenRevocationError` (`500`).

### 8.2 Protected Request Verification Order (`backend/dependencies.py`)
1. Extract `Authorization: Bearer <token>`.
2. Verify JWT signature, algorithm (`HS256`), expiry, and required claims.
3. Check `jti` is **not** in `revoked_tokens`.
4. Reload user record fresh from SQLite (never trust client or token role claims).
5. Confirm `is_active == 1`.
6. Enforce role (`require_manager` / `require_any_authenticated_role`) and ownership (`require_record_owner_or_manager` / SQL `WHERE user_id = ?`).

### 8.3 Initial Manager Provisioning (`backend/bootstrap_manager.py`)
- One-time CLI using `getpass` interactive prompts (no default password, no CLI password flag).
- Executes check-and-insert under `BEGIN IMMEDIATE` to prevent concurrent double-provisioning.
- Permanently disabled once **any** `MANAGER` row exists (active or deactivated).
- Writes atomic `CREATE_USER` audit record.

---

## 9. Machine Learning Architecture and Pipeline

- **Dataset:** Public IBM Telco Customer Churn (`7,043` rows × `21` columns, `11` blank `TotalCharges` rows all with `tenure == 0`). Provenance & SHA-256 documented in `05_Project_Source_Code/data/DATASET_SOURCE.md`. Upstream dataset license not yet verified locally.
- **Feature exclusions (`ml/preprocess.py`):** `customer_reference` (`customerID`) and `churn` (`Churn`) are strictly excluded from the **19 predictive features** (`1` binary int, `3` numeric, `15` categorical).
- **Split & preprocessing:** `80/20` stratified split (`random_state=42`). `ColumnTransformer` fitted **only on training data**:
  - `StandardScaler` on `tenure`, `monthly_charges`, `total_charges`.
  - `passthrough` on `senior_citizen`.
  - `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` on 15 categoricals.
- **Candidate models (`ml/train_model.py`):** `LogisticRegression(max_iter=1000)`, `RandomForestClassifier(n_estimators=300)`, `XGBClassifier(n_estimators=200, learning_rate=0.05, max_depth=4, subsample=0.8, colsample_bytree=0.8)`.
- **Selection rule:** Highest **Recall**, then F1-score, then ROC-AUC (no formally approved ML acceptance thresholds yet).
- **Offline test-split results (`1,409` rows):**

| Model | Version | Accuracy | Precision | Recall | F1-score | ROC-AUC | Confusion Matrix `[[TN,FP],[FN,TP]]` | Selected |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `LogisticRegression` | `1.0.0` | `0.805536` | `0.657233` | **`0.558824`** | `0.604046` | `0.841957` | `[[926,109],[165,209]]` | **Yes** |
| `XGBoost` | `1.0.0` | `0.807665` | `0.665595` | `0.553476` | `0.604380` | `0.846666` | `[[931,104],[167,207]]` | No |
| `RandomForest` | `1.0.0` | `0.783534` | `0.616162` | `0.489305` | `0.545455` | `0.820772` | `[[921,114],[191,183]]` | No |

- **Artifact storage:** Joblib dictionary (`model`, `preprocessor`, `feature_names`, `model_name`, `model_version`, `background_sample`) saved to `saved_models/churn_model_bundle.joblib` (gitignored).
- **Inference & label mapping (`ml/predict.py`):** `Yes` → `Churn`, `No` → `No Churn`. Risk cutoffs from env (`RISK_THRESHOLD_LOW=0.33`, `RISK_THRESHOLD_HIGH=0.66` — flagged `Pending Business Approval`).

---

## 10. SHAP Explainability Implementation

Implemented in `ml/explainability.py`:
- Selects `shap.LinearExplainer(model, background_sample)` for linear models and `shap.TreeExplainer(model)` for tree models.
- Normalizes SHAP outputs across model families into `(n_samples, n_features)` for the positive churn class.
- Ranks top-`k` (`1`–`19`, default `5`) features by `abs(shap_value)` and maps encoded names (`num__*`, `bin__*`, `cat__*`) back to humanized feature labels and raw values.
- Assigns direction: `increases_churn_risk` (`> 0`), `decreases_churn_risk` (`< 0`), `neutral` (`0`).
- Embeds `NON_CAUSAL_DISCLAIMER` inside every explanation object; persisted as JSON in `prediction_history.explanation`.
- Note: `LinearExplainer` uses SHAP's default subsample limit (`max_samples=100` from the `200`-row background sample).

---

## 11. Customer Data Upload and Validation

Implemented in `backend/services/upload_service.py` and `backend/routes/customers.py`:
- **Format & limits:** `.csv` and `.xlsx` only; max `10 MB` (enforced via `await file.read(MAX_UPLOAD_SIZE_BYTES + 1)` before buffering); max `10,000` rows.
- **Header mapping:** Accepts IBM Telco CamelCase or internal snake_case headers; rejects missing required columns or duplicate mapped columns; drops `churn` target column if present.
- **Row validation:** Checks `customer_reference`, `senior_citizen` (`0`/`1`), `tenure` (non-negative int), `monthly_charges` (finite `>= 0`), `total_charges` (finite `>= 0`; blank → `0.0` only when `tenure == 0`), and all 15 categorical columns.
- **Duplicate rule *(Pending Business Approval)*:** First occurrence of repeated `customer_reference` within one upload is retained; subsequent occurrences are rejected as `duplicate_customer_reference`.
- **Staging & cleanup:** Files with `valid_records > 0` are written to `CHURN_UPLOAD_STAGING_DIR` (`upload_{upload_id}.{ext}`) with path-traversal guard (`staging_root in candidate.parents`). All-invalid uploads (`VALIDATION_FAILED`) are **not** staged. Startup `lifespan` deletes files older than `STAGED_FILE_TTL_MINUTES` (default `60`).

---

## 12. Single and Batch Prediction Processing

Implemented in `backend/services/prediction_service.py`:
- **Single prediction (`run_single_prediction`):** Validates input via `prepare_single_record()`, runs `predict_single()`, persists `customer_data` + `prediction_history` (`batch_id=NULL`) inside one `BEGIN IMMEDIATE` transaction.
- **Batch prediction (`run_batch_prediction`):**
  1. Verifies upload exists, caller owns it (or is `MANAGER`), status is not already final, and `valid_records > 0`.
  2. Re-loads and re-validates the staged file.
  3. Runs bulk `predict_dataframe()`; if bulk inference raises, falls back to row-by-row `predict_single()` recording `prediction_error` entries for failed rows.
  4. **Option A persistence:** Opens **one** outer `BEGIN IMMEDIATE` transaction for the batch and wraps each row insert in a nested `SAVEPOINT sp_row_{row_num}` (`RELEASE` on success, `ROLLBACK TO` + `RELEASE` + `storage_error` on row failure). Preserves full SQLite durability (no WAL/sync relaxation) while cutting 10,000-row runtime from `244.71s` to `2.07s`.
  5. Updates `upload_history` (`COMPLETED` / `PARTIAL_SUCCESS` / `FAILED`) enforcing `total = successful + failed`.
  6. If the outer transaction fails, marks `upload_history` as `FAILED` (`successful_records = 0`) and re-raises.
  7. **Always** calls `delete_staged_file()` in `finally`.

---

## 13. Backend API Design and Endpoints

Registered in `backend/main.py` (`audit_logs.router` intentionally registered **before** `users.router` so `/users/audit-logs` resolves ahead of `/users/{user_id}`):

| Method | Path | Auth / Role | Request Body / Query Params | Success Response |
| :---: | :--- | :--- | :--- | :--- |
| `POST` | `/auth/login` | Public | `{ identifier?, email?, username?, password }` | `200`: `access_token`, `token_type`, `expires_in`, `expires_at`, `user` |
| `POST` | `/auth/logout` | Any auth | Bearer token | `200`: `{ revoked, message }` |
| `GET` | `/users` | `MANAGER` | — | `200`: `{ users[], total }` (no hashes) |
| `POST` | `/users` | `MANAGER` | `{ full_name, email, username?, password, role }` | `201`: `UserPublic` |
| `PATCH` | `/users/{user_id}` | `MANAGER` | `{ full_name?, email?, username?, role?, password? }` (`model_fields_set` for `username`) | `200`: `UserPublic` |
| `PATCH` | `/users/{user_id}/deactivate` | `MANAGER` | — | `200`: `UserPublic` |
| `GET` | `/users/audit-logs` | `MANAGER` | Query: `actor_user_id?`, `target_user_id?`, `action?`, `limit` (`1–500`), `offset` | `200`: `{ audit_logs[], total, limit, offset }` |
| `POST` | `/customers/upload` | Any auth | `multipart/form-data` (`file`) | `200`: `UploadResponse` (`upload_id`, counts, errors, `upload_status`) |
| `POST` | `/predict/single` | Any auth | Customer JSON; Query: `include_explanation`, `top_k` (`1–19`) | `200`: `SinglePredictionResponse` |
| `POST` | `/predict/batch` | Any auth *(owner/Mgr)* | `{ upload_id, include_explanation, top_k }` | `200`: `BatchPredictionResponse` |
| `GET` | `/predictions/history` | Any auth *(scoped)* | Query: `customer_reference?`, `risk_category?`, `batch_id?`, `user_id?` (Mgr), `limit`, `offset` | `200`: `{ predictions[], total, limit, offset }` |
| `GET` | `/dashboard/summary` | `MANAGER` | — | `200`: KPIs, risk dist, `analytics`, `recent_predictions`, `upload_summary`, `selected_model` |
| `GET` | `/model/metrics` | `MANAGER` | — | `200`: `{ models[], selected_model, ml_acceptance_thresholds_status, note }` |
| `GET` | `/ai/status` *(ext)* | Any auth | — | `200`: `{ available, primary_model, fallback_model, active_model, installed_models[], disclaimer, message }` |
| `POST` | `/ai/explain` *(ext)* | Any auth | `{ predicted_label, churn_probability, risk_category, factors[] }` | `200`: `AiTextResponse` |
| `POST` | `/ai/batch-summary` *(ext)* | Any auth | Aggregate batch & risk counts | `200`: `AiTextResponse` |
| `POST` | `/ai/manager-summary` *(ext)* | `MANAGER` | — *(reads authorized DB KPIs server-side)* | `200`: `AiTextResponse` |

*(Note: Routes currently return typed Python dicts without Pydantic `response_model` declarations; TypeScript contracts in `frontend_react/src/types/` are manually synchronized.)*

---

## 14. React Frontend Architecture and Routing

Location: `05_Project_Source_Code/frontend_react/src/`

- **API layer (`src/services/`):** Single shared Axios instance (`api.ts`, `baseURL: import.meta.env.VITE_API_BASE_URL || '/api'`, `30s` default / `120s` upload+batch+AI timeout). Request interceptor attaches in-memory Bearer token (excluding `/auth/login`) and clears `Content-Type` for `FormData`. Response interceptor fires `unauthorizedHandler` on protected `401` (excluding `/auth/login` and `/auth/logout`) before normalizing errors to `ApiError`.
- **Types (`src/types/`):** Strict zero-`any` TypeScript contracts (`common`, `auth`, `user`, `customer`, `prediction`, `dashboard`, `model`, `audit`, `ai`).
- **State (`src/context/`):**
  - `AuthContext.tsx` (`useAuth`): manages `user`, `role`, `isAuthenticated`, `isLoading`, `authNotice`, `login()`, `logout()` — JWT stays strictly in memory (`api.ts`).
  - `PredictionWorkspaceContext.tsx` (`usePredictionWorkspace`): mounted **inside** `<ProtectedRoute>` so logout unmounts and clears in-memory `lastUploadId`, `lastSingleResult`, `lastBatchResult`, and `selectedExplanation`.
- **Routing (`src/App.tsx`):**
  - `/login` (`PublicOnlyRoute`) → `LoginPage`.
  - `/` (`ProtectedRoute`) → redirects by role (`/manager/dashboard` or `/employee/upload`).
  - `/manager/*` (`allowedRoles={['MANAGER']}`): `dashboard`, `reports`, `model-metrics`, `predictions`, `users`, `audit-logs`.
  - `/employee/*` (`allowedRoles={['RETENTION_EMPLOYEE']}`): `upload`, `predict-single`, `predict-batch`, `results`, `explanations`, `predictions`.
  - `*` → `NotFoundPage`. Safe redirect validation (`resolvePostLoginPath`) blocks open redirects and cross-role post-login targets.

---

## 15. UI Component and Design Architecture

- **Shell (`src/components/layout/`):** Sticky `264px` navy sidebar (`AppSidebar`), sticky `68px` white header (`AppHeader`), responsive drawer `< 960px` with `Escape` & derived route-change close (`mobileOpenPath === location.pathname`), skip-to-content link.
- **Shared components (`src/components/common/`):** `RouteGuards.tsx`, `ShapExplanationPanel.tsx` (CSS diverging bars + disclaimer), `AiInsightPanel.tsx` (informational badge + graceful `503`/`504` errors), `PredictionHistoryView.tsx` (shared Employee/Manager table & filters).
- **Design tokens (`src/index.css`):** Neutral slate canvas (`#f3f6fb`), white cards (`#ffffff`), primary blue (`#1d4ed8`), accessible focus ring, semantic status pills (success green, warning amber, danger red, info blue, AI indigo).
- **No external UI or chart libraries:** All bars, KPI cards, confusion matrices, and modals use clean semantic HTML + scoped CSS (`prefers-reduced-motion` aware).
- **Responsive breakpoints:** `960px`, `900px`, `720px`, `640px`, `480px`.

---

## 16. Ollama AI Integration and Isolation

Implemented in `backend/services/ollama_service.py` and `backend/routes/ai.py`:
- **Strict isolation:** Completely decoupled from `ml/`, `prediction_service.py` write paths, and SQLite mutations.
- **Loopback enforcement:** Rejects non-loopback `OLLAMA_BASE_URL` unless `OLLAMA_ALLOW_REMOTE=1`.
- **Fallback logic:** Calls `POST /api/generate` with `llama3.2:3b` (`stream: false`, `temperature: 0.2`, `num_predict: 320`); falls back to `llama3.2:1b` on HTTP `404` or `"not found"`.
- **Non-PII prompts:** `ExplainPredictionRequest` has no `customer_reference` field; batch/manager prompts include aggregate counts only.
- **Error mapping:** `ConnectError`/disallowed host → `503`, `TimeoutException` → `504`, malformed/empty/HTTP error → `502`.
- **Output envelope:** Always includes `generated_by: "ollama_local"`, `informational_only: true`, `model_used`, `fallback_used`, and `AI_DISCLAIMER`.

---

## 17. Error Handling, Logging and Audit

- **Sanitized API errors:** Global FastAPI exception handler returns generic `500` JSON (`{"detail": "An unexpected internal server error occurred."}`); SQLite errors return safe service-specific `500` messages.
- **Transactional audit logging (`backend/services/audit_service.py`):** `record_audit_log()` joins the caller's open SQLite transaction so user mutations and audit inserts commit or roll back atomically. Recursively enforces `FORBIDDEN_AUDIT_KEYS` (`password`, `password_hash`, `token`, `access_token`, `jwt`, `secret`, `authorization`, `jti`, etc.).
- **Frontend safety:** Zero `console.*` logging of credentials, JWTs, or customer data; client-side `AuditLogsPage` adds defensive key redaction on top of backend enforcement.

---

## 18. Configuration and Environment Variables

| Variable | Consumer | Default | Purpose |
| :--- | :--- | :--- | :--- |
| `JWT_SECRET_KEY` | FastAPI | *(required, `>= 32` chars)* | Signing/verification secret for `HS256` JWTs |
| `JWT_EXPIRE_MINUTES` | FastAPI | `30` | Access token TTL in minutes |
| `JWT_ISSUER` / `JWT_AUDIENCE` | FastAPI | *(optional)* | Optional JWT `iss` / `aud` claim verification |
| `PASSWORD_MIN_LENGTH` | FastAPI / Bootstrap | `12` (`>= 8`) | Minimum password length |
| `CHURN_DB_PATH` | FastAPI / CLI / ML | `database/churn_prediction.db` | SQLite database file path |
| `CHURN_UPLOAD_STAGING_DIR` | FastAPI | `data/_staging` | Temporary upload staging directory |
| `STAGED_FILE_TTL_MINUTES` | FastAPI | `60` | Startup purge TTL for abandoned staged files |
| `CHURN_MODEL_PATH` | FastAPI | `saved_models/churn_model_bundle.joblib` | Saved Joblib bundle path |
| `RISK_THRESHOLD_LOW` / `HIGH` | FastAPI | `0.33` / `0.66` | Risk tier cutoffs *(Pending Business Approval)* |
| `CHURN_API_BASE_URL` | Streamlit | `http://127.0.0.1:8000` | FastAPI base URL for Streamlit |
| `VITE_API_BASE_URL` | React | `/api` | Axios base URL override |
| `OLLAMA_BASE_URL` | FastAPI (`/ai/*`) | `http://127.0.0.1:11434` | Local Ollama endpoint |
| `OLLAMA_PRIMARY_MODEL` / `FALLBACK_MODEL` | FastAPI (`/ai/*`) | `llama3.2:3b` / `llama3.2:1b` | Primary and fallback Ollama models |
| `OLLAMA_TIMEOUT_SECONDS` | FastAPI (`/ai/*`) | `45.0` | Timeout per Ollama generation call |
| `OLLAMA_ALLOW_REMOTE` | FastAPI (`/ai/*`) | *(unset)* | Set `1` only to permit non-loopback host |

*(Note: `backend/main.py` does not call `load_dotenv()`; export variables in the launching shell.)*

---

## 19. Deployment and Installation

Local Windows V1.0 setup (see root `README.md` for copy-paste PowerShell commands):
1. Python `3.12` venv at `05_Project_Source_Code\.venv` + `pip install -r 05_Project_Source_Code\requirements.txt`.
2. Download public IBM Telco CSV (per `data/DATASET_SOURCE.md`) and run `ml/train_model.py` to generate the local Joblib bundle and populate `model_metrics`.
3. Run `init_db()` (or let FastAPI `lifespan` run it) and execute `backend/bootstrap_manager.py` once.
4. Export `JWT_SECRET_KEY` and start FastAPI (`uvicorn backend.main:app --app-dir 05_Project_Source_Code --host 127.0.0.1 --port 8000`).
5. Start React dev server (`cd frontend_react && npm install && npm run dev`, `http://127.0.0.1:5173`) — or optionally Streamlit (`:8501`).
6. Optionally run local Ollama with `llama3.2:3b` and `llama3.2:1b` pulled.

For production deployment (out of V1.0 scope), place `dist/` behind a reverse proxy (HTTPS/TLS) routing `/api/*` to FastAPI, migrate SQLite → PostgreSQL + Alembic, add rate limiting, secrets management, automated backups, and monitoring.

---

## 20. Testing Strategy and Verification Results

- **Backend suite (`04_Testing/`, 11 modules):** Uses isolated temporary SQLite databases & temp staging dirs (`monkeypatch.setenv("CHURN_DB_PATH", ...)`). Covers `TDD-TC-001`–`TDD-TC-028`, `TC-001`–`TC-039`, and `test_ollama_integration.py` (6 mocked HTTP tests).
- **Latest verified `pytest` run:** **`73 passed, 0 failed, 0 skipped, 2 non-blocking warnings`** (`57.76s`).
  - Pre-existing warnings: `StarletteDeprecationWarning` (`httpx` vs `httpx2`) and intentional `InsecureKeyLengthWarning` in `test_auth.py` (`HS512` rejection test).
- **Frontend verification:** `npm run build` (`tsc -b && vite build`) **passed** (`0` errors); `npm run lint` (`oxlint`) **passed** (`0` errors, `2` non-blocking Fast Refresh warnings on context exports). Static security scan: `0` code violations.
- **Not yet executed:** Automated React unit/E2E tests, live browser walkthrough of React pages, and live Ollama `/api/generate` end-to-end generation (`check_ollama_status()` live reachability passed with `llama3.2:3b`).

---

## 21. Performance Considerations

Verified local Windows benchmarks (`test_performance.py`, isolated SQLite, post-Option A):

| ID | Operation | Target | Measured Result |
| :--- | :--- | :---: | :--- |
| `PT-001` | `POST /auth/login` (`n=6`) | `< 3.0 s` | `max 0.0658 s` |
| `PT-002` | `GET /dashboard/summary` (`10,006` rows, `n=5`) | `< 5.0 s` | `max 0.2249 s` |
| `PT-003` | `POST /predict/single` + SHAP (`n=6`) | `< 3.0 s` | `max 0.1279 s` |
| `PT-004` | `POST /predict/batch` (`10,000` rows + SHAP + DB + cleanup) | `< 60.0 s` | **`2.0693 s`** *(was `244.71 s`)* |
| `PT-005a` | `POST /customers/upload` (`10,000`-row CSV, `n=3`) | `< 15.0 s` | `max 0.2296 s` |
| `PT-005b` | `POST /customers/upload` (`10,000`-row XLSX, `n=3`) | `< 15.0 s` | `max 2.4192 s` |

**Scaling notes:**
- `_aggregate_important_factors()` scans/parses all `prediction_history.explanation` JSON rows in Python on each `/dashboard/summary` call — consider materialized rollups at large scale.
- `load_model_bundle()` reads the Joblib bundle from disk on each prediction request — cache by `(path, mtime)` if throughput increases.
- Batch responses return all predicted rows in one JSON payload (`~12.89 MB` for 10,000 rows with SHAP); React mitigates DOM cost via client-side pagination (`25`/`50`/`100`).

---

## 22. Security and Privacy Considerations

- **Strengths:** Argon2 hashing, env-only `JWT_SECRET_KEY`, `HS256` alg pinning, `jti` revocation, live DB role/active checks, zero browser token/PII storage in React, parameterized SQL, foreign-key enforcement, strict `finally` staging deletion, non-PII loopback Ollama proxy, forbidden audit-key validation.
- **Hardening opportunities before non-local rollout:** HTTPS/TLS termination, login and `/ai/*` rate limiting, invoking `cleanup_expired_revoked_tokens()` during `lifespan` startup, `joblib` SHA-256 verification before load, security response headers (`CSP`, `X-Content-Type-Options`, `Referrer-Policy`), and automated retention/purging job once policy is approved.

---

## 23. Known Limitations and Constraints

1. No `GET /health` endpoint and no `CORSMiddleware` (dev uses Vite proxy; prod `dist/` needs reverse proxy or CORS).
2. `backend/main.py` does not auto-load `.env` files (`python-dotenv` is installed but unused).
3. `cleanup_expired_revoked_tokens()` exists in `authentication.py` but is not called on startup.
4. No Pydantic `response_model` declarations on FastAPI routes.
5. Minor duplicated validation rules between `ml/preprocess.py` and `upload_service.py`.
6. Sync `httpx.Client` inside `/ai/*` routes can occupy FastAPI threadpool threads during slow LLM responses (`45s` timeout).
7. `GET /ai/status` is implemented in backend & React service layer but not yet surfaced as a header/status indicator.
8. Dual frontends (`frontend_react/` and legacy `frontend/`) coexist with minor parity difference (React restricts `/employee/*` nav to `RETENTION_EMPLOYEE`).
9. No React automated test suite or CI/CD pipeline yet.

---

## 24. Pending Technical Decisions

1. Formal approval of BRD `V1.1`, FRD `V1.2`/`1.3-md`, TDD `V1.4`/`1.5-md`.
2. Production RDBMS migration path (PostgreSQL + Alembic) and automated backup/retention jobs.
3. Approved `Low`/`Medium`/`High` risk thresholds (`0.33`/`0.66` dev defaults) and ML acceptance targets.
4. Confirmation of first-occurrence duplicate handling and partial batch processing rules.
5. React `/employee/*` route access policy for `MANAGER` accounts and retirement timeline for legacy Streamlit UI.
6. Upstream IBM dataset license verification and public-use permission for any third-party branding assets.
7. Adding `response_model` schemas (plus OpenAPI TS generation), `GET /health`, login/AI rate limiting, and `revoked_tokens` startup cleanup.

---

## 25. Glossary

| Term | Definition |
| :--- | :--- |
| **Argon2** | Memory-hard password hashing algorithm used by `backend/authentication.py`. |
| **`BEGIN IMMEDIATE`** | SQLite transaction mode acquiring a `RESERVED` write lock immediately to prevent write-conflict races. |
| **`jti`** | Unique JWT token identifier claim stored in `revoked_tokens` on logout. |
| **Joblib** | Python serialization library storing the fitted model, `ColumnTransformer`, metadata, and SHAP background sample. |
| **Loopback** | Host-local network address (`127.0.0.1`, `localhost`, `::1`) preventing external data transmission. |
| **Ollama** | Local LLM runtime invoked optionally via FastAPI for informational summaries only. |
| **Option A** | Batch persistence optimization: one outer `BEGIN IMMEDIATE` transaction + per-row `SAVEPOINT` isolation. |
| **SHAP** | SHapley Additive exPlanations describing feature contributions to a model prediction (non-causal). |
| **SPA** | Single-Page Application (`frontend_react/`, served via Vite in dev and static `dist/` in prod). |
