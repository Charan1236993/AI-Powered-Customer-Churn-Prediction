# AI-Powered Customer Churn Prediction & Retention System

A full-stack, role-based **decision-support application** for telecommunications customer churn analysis, built with **React + TypeScript + Vite**, **FastAPI**, **SQLite**, **Scikit-learn**, **XGBoost**, **SHAP**, an optional local **Ollama** LLM proxy, and the legacy **Streamlit** frontend.

> **Decision-Support Notice:** This system provides churn probability estimates and model-contributing factor explanations to assist authorized personnel. It does **not** automatically approve or reject customers, cancel subscriptions, contact customers, issue discounts or offers, or execute retention campaigns. All final business and retention decisions remain with authorized human users.

---

## Reference Documents (Source of Truth)

- `01_BRD/Customer_Churn_Prediction_BRD_V1.1.docx` — Business Requirements Document (`V1.1`, Final Review Draft – Pending Formal Approval)
- `02_FRD/Customer_Churn_Prediction_FRD_V1.2.docx` — Functional Requirements Document (`V1.2`, Draft for Review)
- `03_Technical_Design/Customer_Churn_Prediction_TDD_V1.4.docx` — Technical Design Document (`V1.4`, Final Review Draft – Pending Formal Approval)

> **Status Notice:** Several business rules, thresholds, and formal document sign-offs remain **Pending Business / Stakeholder Approval**. See [Pending Stakeholder Approvals](#20-pending-stakeholder-approvals).

---

## 1. Business Problem & Project Objectives

Telecommunications companies lose revenue and incur high acquisition costs when existing subscribers discontinue service. Manual analysis makes it difficult to spot at-risk customers early, understand churn-associated factors, or manage prediction records and access securely.

Implemented objectives aligned with BRD `BO-01`–`BO-10`:
- Identify customers likely to churn and compute individual churn probabilities (`0%`–`100%`).
- Categorize customers into `Low`, `Medium`, and `High` risk tiers (using configurable thresholds pending approval).
- Explain major prediction-contributing factors using SHAP (non-causal).
- Support both single-customer predictions and CSV/XLSX batch predictions with partial-batch error handling.
- Maintain prediction history, upload metadata, and management analytics dashboards.
- Enforce backend role-based access control (`MANAGER` vs `RETENTION_EMPLOYEE`), Manager-only user administration, and transactional audit logging.

---

## 2. Main System Capabilities

- **Authentication & Security:** Argon2 password hashing, signed JWT `HS256` tokens, server-side token revocation (`revoked_tokens`), live DB role/active-status checks on every protected request, and one-time CLI initial Manager provisioning.
- **Role-Based Access Control:** Separate permissions enforced by FastAPI dependencies (frontend navigation is UX-only).
- **User Administration & Audit Logs (Manager only):** Create, list, update profile, assign role, reset password, deactivate accounts (blocking self-deactivation and last-active-Manager lockout), and view filtered/paginated non-sensitive audit records.
- **Customer Upload & Validation:** CSV (`.csv`) and Excel (`.xlsx`) upload validation up to **10 MB** and **10,000 rows**, blank `TotalCharges` handling (`tenure == 0` only), first-occurrence duplicate `customer_reference` handling, and temporary staging with automatic cleanup.
- **ML Prediction & Explainability:** Compares Logistic Regression, Random Forest, and XGBoost on the IBM Telco Customer Churn dataset; maps internal `Yes`/`No` classes to `Churn`/`No Churn`; returns top-`k` SHAP factors with direction of influence and a non-causal disclaimer.
- **Management Analytics & History:** KPI summary, risk distribution, contract/tenure/internet service/payment method breakdowns, trends, upload batch summaries, model evaluation metrics, and ownership-scoped prediction history.

---

## 3. Technologies & Verified Versions

Verified inside `05_Project_Source_Code\.venv`:

| Layer | Technology | Installed Version |
| :--- | :--- | :--- |
| Runtime | Python | `3.12.0` (`64 bit AMD64`, Windows) |
| Backend API | FastAPI / Uvicorn / Pydantic | `0.168.4` / `0.58.0` / `2.14.4` |
| Primary Frontend UI | React / TypeScript / Vite | `19.3.1` / `~7.1.2` / `8.4.6` (`frontend_react/`) |
| Frontend HTTP / Routing | Axios / React Router | `1.23.0` / `7.18.8` |
| Frontend Linting | `oxlint` | `1.98.0` |
| Legacy Frontend UI | Streamlit / Requests | `1.69.0` / `2.34.2` (`frontend/`) |
| Local LLM (Optional) | Ollama | Loopback HTTP (`llama3.2:3b`, fallback `llama3.2:1b`) |
| Database | SQLite (Python `sqlite3`) | Standard library |
| Data Processing | Pandas / NumPy / OpenPyXL | `2.3.3` / `2.2.6` / `3.1.5` |
| Machine Learning | Scikit-learn / XGBoost / Joblib | `1.10.0` / `2.1.4` / `1.6.0` |
| Explainability | SHAP | `0.54.1` |
| Security | `argon2-cffi` / `PyJWT` | `25.1.0` / `2.15.1` |
| Config / Uploads | `python-dotenv` / `python-multipart` | `1.2.4` / `0.0.37` |
| Testing | `pytest` / `httpx` | `8.4.2` / `0.29.0` |

*(Note: `python-dotenv` is listed in `requirements.txt`, though `backend/main.py` does not automatically call `load_dotenv()`. Export environment variables directly in the PowerShell session before starting FastAPI.)*

---

## 4. System Architecture & Workflow

```text
User Browser
    │
    ▼
React Frontend (05_Project_Source_Code/frontend_react/, :5173 dev via Vite /api proxy)
  • Stores JWT strictly in module-level memory (never localStorage/sessionStorage)
  • Sends HTTP REST requests with Authorization: Bearer <token>
  • Never connects directly to SQLite or Ollama

Streamlit Legacy Frontend (05_Project_Source_Code/frontend/app.py, :8501)
  • Stores JWT strictly in server-side st.session_state
  • Sends HTTP REST requests with Authorization: Bearer <token>
  • Never connects directly to SQLite
    │
    ▼  (Local loopback: http://127.0.0.1:8000)
FastAPI Backend (05_Project_Source_Code/backend/main.py)
  • Verifies JWT HS256 signature, alg, exp, required claims, jti revocation
  • Reads current is_active & role live from SQLite on every protected request
  • Routes: auth, audit_logs, users, customers, predictions, dashboard, model, ai
  • Services: user_service, audit_service, upload_service, prediction_service, ollama_service
    │                                    │                                    │
    ▼                                    ▼                                    ▼
SQLite Database                    ML & Explainability Layer            Local Ollama (optional)
(7 tables, FK=ON, transactions)    (Joblib bundle + SHAP explanations)  (127.0.0.1:11434 loopback)
```

---

## 5. Project Folder Structure

```text
Customer_Churn_Prediction_Project/
├── 01_BRD/
│   └── Customer_Churn_Prediction_BRD_V1.1.docx
├── 02_FRD/
│   └── Customer_Churn_Prediction_FRD_V1.2.docx
├── 03_Technical_Design/
│   └── Customer_Churn_Prediction_TDD_V1.4.docx
├── 04_Testing/
│   ├── Requirements_Traceability_Matrix.md
│   ├── test_audit_logs.py
│   ├── test_auth.py
│   ├── test_database.py
│   ├── test_frontend.py
│   ├── test_ml_pipeline.py
│   ├── test_ollama_integration.py
│   ├── test_performance.py
│   ├── test_permissions.py
│   ├── test_predictions.py
│   ├── test_upload.py
│   └── test_users.py
├── 05_Project_Source_Code/
│   ├── backend/
│   │   ├── __init__.py
│   │   ├── authentication.py
│   │   ├── bootstrap_manager.py
│   │   ├── dependencies.py
│   │   ├── main.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── ai.py
│   │   │   ├── audit_logs.py
│   │   │   ├── auth.py
│   │   │   ├── customers.py
│   │   │   ├── dashboard.py
│   │   │   ├── model.py
│   │   │   ├── predictions.py
│   │   │   └── users.py
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── audit_service.py
│   │       ├── ollama_service.py
│   │       ├── prediction_service.py
│   │       ├── upload_service.py
│   │       └── user_service.py
│   ├── data/
│   │   ├── DATASET_SOURCE.md
│   │   └── Telco-Customer-Churn.csv
│   ├── database/
│   │   ├── __init__.py
│   │   ├── churn_prediction.db
│   │   ├── db_connection.py
│   │   ├── models.py
│   │   └── schema.sql
│   ├── frontend/
│   │   ├── __init__.py
│   │   ├── api_client.py
│   │   ├── app.py
│   │   ├── session.py
│   │   └── views.py
│   ├── frontend_react/
│   │   ├── public/
│   │   ├── src/
│   │   ├── package.json
│   │   ├── package-lock.json
│   │   └── vite.config.ts
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── explainability.py
│   │   ├── predict.py
│   │   ├── preprocess.py
│   │   └── train_model.py
│   ├── saved_models/
│   │   └── churn_model_bundle.joblib
│   ├── README.md
│   └── requirements.txt
└── 06_Presentation/
```

*(Note: `05_Project_Source_Code\.venv`, `node_modules/`, `dist/`, `database/churn_prediction.db`, `saved_models/*.joblib`, `data/Telco-Customer-Churn.csv`, and `data/_staging/*` are excluded from the public repository via the root `.gitignore`.)*

---

## 6. Windows Python 3.12 Setup & Dependency Installation

Run all commands from the project root directory in **Windows PowerShell**:

```powershell
Set-Location <path-to-repository>\Customer_Churn_Prediction_Project
```

Create the Python 3.12 virtual environment (skip if `05_Project_Source_Code\.venv` already exists):

```powershell
py -3.12 -m venv 05_Project_Source_Code\.venv
```

Install dependencies from `requirements.txt`:

```powershell
05_Project_Source_Code\.venv\Scripts\python.exe -m pip install -r 05_Project_Source_Code\requirements.txt
```

---

## 7. Environment Variable Configuration

Set variables in the **same PowerShell window** used to start the process:

| Variable | Required By | Default | Description |
| :--- | :--- | :--- | :--- |
| `JWT_SECRET_KEY` | **FastAPI** | *(none — required, min 32 chars)* | Secret key used to sign/verify `HS256` JWTs. Never hardcoded in source code. |
| `JWT_EXPIRE_MINUTES` | FastAPI | `30` | Positive integer access-token lifetime in minutes. |
| `JWT_ISSUER` | FastAPI | *(unset / optional)* | Optional JWT `iss` claim added and verified when set. |
| `JWT_AUDIENCE` | FastAPI | *(unset / optional)* | Optional JWT `aud` claim added and verified when set. |
| `PASSWORD_MIN_LENGTH` | FastAPI / Bootstrap | `12` | Configurable minimum password length (must be `>= 8`). |
| `CHURN_DB_PATH` | FastAPI / Bootstrap / Training | `05_Project_Source_Code\database\churn_prediction.db` | SQLite database file path override. |
| `CHURN_UPLOAD_STAGING_DIR` | FastAPI | `05_Project_Source_Code\data\_staging` | Temporary directory for staged uploads awaiting batch prediction. |
| `STAGED_FILE_TTL_MINUTES` | FastAPI | `60` | Age threshold for startup cleanup of abandoned staged files. |
| `CHURN_MODEL_PATH` | FastAPI | `05_Project_Source_Code\saved_models\churn_model_bundle.joblib` | Override path for the saved Joblib model bundle. |
| `RISK_THRESHOLD_LOW` | FastAPI | `0.33` *(Pending Business Approval)* | Upper cutoff for `Low` risk (`0 < low < high < 1`). |
| `RISK_THRESHOLD_HIGH` | FastAPI | `0.66` *(Pending Business Approval)* | Lower cutoff for `High` risk (`0 < low < high < 1`). |
| `CHURN_API_BASE_URL` | **Streamlit** | `http://127.0.0.1:8000` | Base URL used by `frontend/api_client.py` to reach FastAPI. |
| `VITE_API_BASE_URL` | **React** | `/api` | Optional Axios base URL override (dev uses Vite proxy to `http://127.0.0.1:8000`). |
| `OLLAMA_BASE_URL` | FastAPI (`/ai/*`) | `http://127.0.0.1:11434` | Local loopback Ollama endpoint. Non-loopback hosts are rejected by default. |
| `OLLAMA_PRIMARY_MODEL` | FastAPI (`/ai/*`) | `llama3.2:3b` | Primary local Ollama model name. |
| `OLLAMA_FALLBACK_MODEL` | FastAPI (`/ai/*`) | `llama3.2:1b` | Fallback local Ollama model used when the primary model is unavailable (`404`). |
| `OLLAMA_TIMEOUT_SECONDS` | FastAPI (`/ai/*`) | `45.0` | Timeout in seconds for Ollama generation requests. |
| `OLLAMA_ALLOW_REMOTE` | FastAPI (`/ai/*`) | *(unset)* | Set to `1` only to explicitly allow a non-loopback `OLLAMA_BASE_URL`. |

Example: generate a secure random `JWT_SECRET_KEY` in memory for the current PowerShell session (never prints the value):

```powershell
$bytes = New-Object byte[] 32
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$env:JWT_SECRET_KEY = ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
Remove-Variable bytes
```

> Streamlit does **not** need `JWT_SECRET_KEY`. Only FastAPI signs and verifies JWTs.

---

## 8. Database Initialization

SQLite schema (`05_Project_Source_Code/database/schema.sql`) defines **7 tables** with `PRAGMA foreign_keys = ON`, `CHECK` constraints, and parameterized queries:

1. `users` — accounts, Argon2 `password_hash`, `role` (`MANAGER` / `RETENTION_EMPLOYEE`), `is_active`, case-insensitive unique email & optional username indexes.
2. `customer_data` — `customer_id` PK (never `customer_reference`), indexed `customer_reference`, 19 Telco features, `uploaded_by` FK.
3. `upload_history` — upload metadata, validation counts (`total = valid + invalid`), and final processing counts (`total = successful + failed` on final statuses).
4. `prediction_history` — `customer_id`, `user_id`, nullable `batch_id` FKs, internal `predicted_class` (`Yes`/`No`), `churn_probability` (`[0, 1]`), `risk_category` (`Low`/`Medium`/`High`), JSON `explanation`, `model_version`, `prediction_date`.
5. `model_metrics` — standalone offline evaluation table with unique index ensuring at most one `is_selected = 1` row.
6. `user_audit_logs` — `actor_user_id` & `target_user_id` FKs, action enum (`CREATE_USER`, `UPDATE_USER`, `ROLE_CHANGE`, `PASSWORD_RESET`, `DEACTIVATE_USER`), non-sensitive JSON details.
7. `revoked_tokens` — unique JWT `jti` identifiers (`token_id`), `user_id` FK, `revoked_at`, `expires_at` (raw JWTs are never stored).

FastAPI automatically calls `init_db()` during startup (`lifespan`), and `bootstrap_manager.py` / `train_model.py` also initialize the schema when needed. To initialize manually without starting the server:

```powershell
05_Project_Source_Code\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, '05_Project_Source_Code'); from database.db_connection import init_db; print(init_db())"
```

---

## 9. One-Time Initial Manager Account Bootstrap

No public registration endpoint and no hardcoded default password exist. Run this once on a fresh installation:

```powershell
05_Project_Source_Code\.venv\Scripts\python.exe 05_Project_Source_Code\backend\bootstrap_manager.py
```

- Prompts interactively for **Full name**, **Email**, optional **Username**, and hidden **Password** + confirmation via `getpass`. *(No password CLI flag is accepted; `INITIAL_MANAGER_PASSWORD` env var is optionally supported.)*
- Password policy (configurable via `PASSWORD_MIN_LENGTH`, default `12`): requires uppercase, lowercase, digit, and special character.
- Uses a SQLite `BEGIN IMMEDIATE` transaction so concurrent bootstrap attempts cannot create multiple initial Managers.
- Permanently disables itself once any `MANAGER` row exists — even if that Manager account is later deactivated.
- Writes a non-sensitive `CREATE_USER` audit record (`source: initial_cli_bootstrap`).

---

## 10. Running the Application Locally

### Terminal 1 — Start FastAPI Backend
Set `$env:JWT_SECRET_KEY` (see Section 7), then run:

```powershell
05_Project_Source_Code\.venv\Scripts\uvicorn.exe backend.main:app --app-dir 05_Project_Source_Code --host 127.0.0.1 --port 8000
```

Interactive OpenAPI docs (development): `http://127.0.0.1:8000/docs`

### Terminal 2 — Start React Frontend (Primary UI)

```powershell
Set-Location <path-to-repository>\Customer_Churn_Prediction_Project\05_Project_Source_Code\frontend_react
npm install
npm run dev
```

Open in browser: `http://127.0.0.1:5173` (Vite proxies `/api/*` to `http://127.0.0.1:8000`).

### Terminal 3 (Optional) — Start Streamlit Legacy Frontend
In another PowerShell window (optional `$env:CHURN_API_BASE_URL` if not using `http://127.0.0.1:8000`):

```powershell
05_Project_Source_Code\.venv\Scripts\streamlit.exe run 05_Project_Source_Code\frontend\app.py --server.address 127.0.0.1 --server.port 8501
```

Open in browser: `http://127.0.0.1:8501`

---

## 11. User Roles & Permissions

Internal role identifiers are enforced by FastAPI on every protected request using live database values (display names are UI-only):

| Internal Identifier | Display Name |
| :--- | :--- |
| `MANAGER` | Manager |
| `RETENTION_EMPLOYEE` | Customer Retention Employee |

| Capability / Screen | `MANAGER` | `RETENTION_EMPLOYEE` |
| :--- | :---: | :---: |
| Login / Logout | Yes | Yes |
| Customer Upload (CSV / XLSX) | Yes | Yes |
| Single & Batch Predictions | Yes | Yes *(own upload batches only)* |
| Prediction Results & SHAP Explanations | Yes | Yes |
| Prediction History | Application-wide | Own records only |
| Manager Dashboard & Analytics | Yes | **No (`403`)** |
| Model Performance Metrics | Yes | **No (`403`)** |
| User Administration (Create/List/Update/Role/Reset/Deactivate) | Yes | **No (`403`)** |
| User Administration Audit Records | Yes | **No (`403`)** |

*(Note: In the React frontend, `/employee/*` routes are guarded for `RETENTION_EMPLOYEE` for strict workspace separation; FastAPI and the Streamlit legacy UI allow `MANAGER` accounts on upload/prediction endpoints.)*

**Role-change & deactivation enforcement:** Because every protected request checks `revoked_tokens` and reloads `is_active` and `role` from SQLite, role changes and account deactivations take effect on the **next protected request** without waiting for JWT expiry.

---

## 12. Customer Upload, Validation & Batch Workflow

Two-step API workflow (`POST /customers/upload` → `POST /predict/batch`):
1. **Supported formats:** `.csv` and `.xlsx` only.
2. **Limits:** Maximum file size **10 MB**, maximum **10,000 customer rows**.
3. **Validation:** Required columns (`customerID` / `customer_reference` + 19 Telco features), numeric types & non-negative bounds, `senior_citizen` in `{0, 1}`, allowed categorical values, and explicit handling of blank `TotalCharges` (`0.0` only when `tenure == 0`; rejected when `tenure > 0`).
4. **Duplicate handling *(Pending Business Approval)*:** Within a single upload, the **first occurrence** of a repeated `customer_reference` is retained; subsequent duplicates are excluded, reported, and counted in `invalid_records` / `failed_records`. The same `customer_reference` is allowed across separate uploads/predictions.
5. **Partial batch processing:** Valid rows proceed even when other rows fail validation or are duplicated. Two distinct count equations are stored in `upload_history`:
   - Validation stage: `total_records = valid_records + invalid_records`
   - Final processing stage: `total_records = successful_records + failed_records`
6. **Transaction optimization (Option A):** `run_batch_prediction()` persists all valid batch rows and the final `upload_history` update inside **one** outer SQLite `BEGIN IMMEDIATE` transaction with a per-row `SAVEPOINT` (`RELEASE` on success, `ROLLBACK TO` + `RELEASE` on row error). Full SQLite durability is preserved without WAL mode. If the outer transaction fails, all rows roll back and `upload_history` records `FAILED` (`successful_records = 0`).
7. **Temporary file cleanup:** Staged files are **always deleted in a `finally` block** after batch prediction, and abandoned staged files older than `STAGED_FILE_TTL_MINUTES` are purged on FastAPI startup.

---

## 13. Machine Learning Pipeline & SHAP Explainability

- **Dataset:** Public IBM Telco Customer Churn dataset (`05_Project_Source_Code/data/Telco-Customer-Churn.csv`, `7,043` rows × `21` columns, `11` blank `TotalCharges` rows all with `tenure = 0`). Full provenance and SHA-256 checksum are documented in `05_Project_Source_Code/data/DATASET_SOURCE.md`.
- **Feature exclusions:** `customerID` (`customer_reference`) and `Churn` target are **excluded** from model training and prediction features.
- **Split & preprocessing:** `80/20` stratified split (`random_state=42`); `StandardScaler` (numeric) + passthrough (`senior_citizen`) + dense `OneHotEncoder(handle_unknown="ignore")` (15 categoricals), fitted **only on the training split**.
- **Retraining command** *(optional — trained bundle already saved in `saved_models/churn_model_bundle.joblib`)*:

```powershell
05_Project_Source_Code\.venv\Scripts\python.exe 05_Project_Source_Code\ml\train_model.py
```

### Offline Model Evaluation Results (Held-Out 20% Test Split, `1,409` rows)

| Model | Accuracy | Precision | **Recall** | F1-score | ROC-AUC | Confusion Matrix `[[TN, FP], [FN, TP]]` | Selected |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`LogisticRegression`** | `0.805536` | `0.657233` | **`0.558824`** | `0.604046` | `0.841957` | `[[926, 109], [165, 209]]` | **Yes** (`v1.0.0`) |
| `XGBoost` | `0.807665` | `0.665595` | `0.553476` | `0.604380` | `0.846666` | `[[931, 104], [167, 207]]` | No |
| `RandomForest` | `0.783534` | `0.616162` | `0.489305` | `0.545455` | `0.820772` | `[[921, 114], [191, 183]]` | No |

Selection rule: highest **Recall**, with F1-score and ROC-AUC as tie-breakers (no formal business acceptance thresholds are approved yet).

- **Prediction label mapping:** Internal class `Yes` / `No` is mapped consistently to display labels **`Churn`** / **`No Churn`**.
- **SHAP explainability:** Uses `LinearExplainer` for Logistic Regression (with saved background sample) and `TreeExplainer` for Random Forest / XGBoost. Returns top-`k` features, raw values, signed SHAP values, and direction (`increases_churn_risk` / `decreases_churn_risk` / `neutral`). **SHAP explanations describe model behavior and do not establish proof of causation.**

---

## 14. REST API Endpoint Overview (Exact TDD §11.2 Set)

| Method | Endpoint | Access | Purpose |
| :---: | :--- | :--- | :--- |
| `POST` | `/auth/login` | Public | Authenticate active user, issue signed JWT `HS256` |
| `POST` | `/auth/logout` | Authenticated | Revoke current JWT `jti` in `revoked_tokens` |
| `POST` | `/customers/upload` | Both roles | Validate CSV/XLSX, record `upload_history`, stage temp file |
| `POST` | `/predict/single` | Both roles | Single prediction + SHAP + persist `customer_data` & `prediction_history` |
| `POST` | `/predict/batch` | Both roles *(owner or Manager)* | Partial-safe batch prediction + persist + delete staged file |
| `GET` | `/predictions/history` | Both roles *(scoped)* | Paginated/filtered history (`MANAGER`: all; `RETENTION_EMPLOYEE`: own only) |
| `GET` | `/dashboard/summary` | `MANAGER` only | KPIs, risk counts, embedded FR-010 analytics, trends, recent history, upload summary |
| `GET` | `/model/metrics` | `MANAGER` only | Stored offline model comparison metrics (no retraining) |
| `GET` | `/users` | `MANAGER` only | List registered accounts (no `password_hash`) |
| `POST` | `/users` | `MANAGER` only | Create user (`201 Created`) + transactional audit log |
| `PATCH` | `/users/{user_id}` | `MANAGER` only | Update profile, role, or reset password + audit log + safety guards |
| `PATCH` | `/users/{user_id}/deactivate` | `MANAGER` only | Deactivate account + audit log + safety guards |
| `GET` | `/users/audit-logs` | `MANAGER` only | Filtered/paginated non-sensitive audit log entries |
| `GET` | `/ai/status` | Both roles | Check local Ollama reachability and installed models (extension beyond TDD §11.2) |
| `POST` | `/ai/explain` | Both roles | Plain-English informational explanation of prediction + SHAP factors (no customer ID) |
| `POST` | `/ai/batch-summary` | Both roles | Informational summary of aggregate batch counts and risk tiers |
| `POST` | `/ai/manager-summary` | `MANAGER` only | Executive briefing generated from authorized aggregate dashboard KPIs |

*(Note: `audit_logs.router` is registered before `users.router` in `backend/main.py` so `/users/audit-logs` resolves unambiguously before `/users/{user_id}`.)*

---

## 15. Prediction History & Management Dashboard

- **Prediction History (`GET /predictions/history`):** Supports `customer_reference`, `risk_category`, `batch_id`, Manager-only `user_id`, `limit` (`1`–`500`), and `offset` (`>= 0`). Passing another employee's `user_id` as a `RETENTION_EMPLOYEE` returns `403`.
- **Manager Dashboard (`GET /dashboard/summary`):** Displays empty-state messaging when no predictions exist; otherwise shows total customers analysed, total predictions, churn vs no-churn counts & percentage, `Low`/`Medium`/`High` risk counts (marked `Pending Business Approval`), embedded FR-010 analytics (`contract`, `tenure` buckets, `internet_service`, `payment_method`, aggregated SHAP factors with non-causal disclaimer, churn trends), recent predictions, upload batch summary, and selected model offline metrics.

---

## 16. Automated Testing & Verified Results

All automated tests live in `04_Testing/` and use **isolated temporary SQLite databases** and temporary staging directories (never touching the live database):

```powershell
# Run the complete test suite (including performance benchmarks)
05_Project_Source_Code\.venv\Scripts\python.exe -m pytest 04_Testing -v

# Run performance benchmarks with full printed timings
05_Project_Source_Code\.venv\Scripts\python.exe -m pytest 04_Testing\test_performance.py -v -s
```

**Latest verified full suite result:**
- **`73 passed, 0 failed, 0 skipped, 2 non-blocking warnings`** (`57.76s`)
- Covers: `test_database.py` (11), `test_auth.py` (9), `test_users.py` (4), `test_audit_logs.py` (4), `test_ml_pipeline.py` (10), `test_upload.py` (4), `test_predictions.py` (6), `test_frontend.py` (5), `test_permissions.py` (8), `test_performance.py` (6), `test_ollama_integration.py` (6).

**React frontend static verification (`frontend_react/`):**
- `npm run build` (`tsc -b && vite build`): **passed** (`0` errors).
- `npm run lint` (`oxlint`): **0 errors**, `2` non-blocking Fast Refresh warnings on context exports (`AuthContext.tsx`, `PredictionWorkspaceContext.tsx`).
- No automated React unit/E2E test suite is implemented yet.

---

## 17. Measured Performance Benchmark Results

Measured on Windows 11 (`Intel64 Family 6 Model 140 Stepping 1`, `8` logical CPUs, Python `3.12.0`) against isolated temporary SQLite databases using datasets derived from `Telco-Customer-Churn.csv`:

| ID | Operation | Proposed Target | Measured Result (Post-Option A) | Status |
| :--- | :--- | :---: | :--- | :---: |
| `PT-001` | `POST /auth/login` (`n=6`) | `< 3.0 s` | `max 0.0658 s` (`cold=0.0652s`, `avg=0.0640s`, `median=0.0642s`) | **PASS** |
| `PT-002` | `GET /dashboard/summary` *(10,006 stored predictions, `n=5`)* | `< 5.0 s` | `max 0.2249 s` (`cold=0.2211s`, `avg=0.2164s`, `median=0.2211s`) | **PASS** |
| `PT-003` | `POST /predict/single` *(with SHAP `top_k=5`, `n=6`)* | `< 3.0 s` | `max 0.1279 s` (`cold=0.1279s`, `avg=0.0594s`, `median=0.0461s`) | **PASS** |
| `PT-004` | `POST /predict/batch` *(10,000 valid rows + SHAP + DB + cleanup, `n=1`)* | `< 60.0 s` | **`2.0693 s`** *(pre-optimization baseline: `244.7057 s`)* | **PASS** |
| `PT-005a` | `POST /customers/upload` *(10,000-row CSV, `1.29 MB`, `n=3`)* | `< 15.0 s` | `max 0.2296 s` (`cold=0.2296s`, `avg=0.2130s`, `median=0.2096s`) | **PASS** |
| `PT-005b` | `POST /customers/upload` *(10,000-row XLSX, `0.74 MB`, `n=3`)* | `< 15.0 s` | `max 2.4192 s` (`cold=2.2957s`, `avg=2.3720s`, `median=2.4011s`) | **PASS** |

---

## 18. Security Considerations

- Passwords hashed with **Argon2**; plain-text passwords and hashes never logged, displayed, or returned by APIs.
- `audit_service.record_audit_log()` recursively rejects forbidden secret keys (`password`, `password_hash`, `token`, `access_token`, `jwt`, `secret`, `authorization`, `jti`, etc.).
- JWT `HS256` secret loaded exclusively from `JWT_SECRET_KEY` (minimum 32 chars, no hardcoded fallback); unexpected signing algorithms rejected.
- Logout inserts only the token's `jti` into `revoked_tokens` (never raw JWTs); failed revocation never reports server-side logout success, while the frontend still clears local session state.
- Manager safety rules block self-deactivation and deactivation/demotion of the last active `MANAGER`.
- Parameterized SQL queries, foreign-key enforcement, and sanitized `500` error responses prevent SQL injection and internal detail leakage.
- Local loopback (`127.0.0.1`) is used for V1.0 development; **HTTPS must be configured before any network-accessible deployment**.
- Never commit secrets, `.env` files, or production databases containing customer data to version control.

---

## 19. Known Warnings & Limitations

1. **Test warning (`StarletteDeprecationWarning`):** `fastapi/testclient.py` warns that `httpx` with `starlette.testclient` is deprecated in favor of `httpx2`.
2. **Test warning (`InsecureKeyLengthWarning`):** Intentionally triggered in `test_auth.py::test_jwt_hs256_lifecycle_and_invalid_tokens` when verifying rejection of an `HS512` token signed with a 44-byte secret.
3. **Streamlit deprecation notice:** `frontend/views.py` uses `use_container_width=True`, which Streamlit `1.69.0` warns will be replaced by `width="stretch"`.
4. **PyArrow conversion notice:** Mixed numeric/string values in the `Customer Value` column of the SHAP factor table trigger a benign PyArrow auto-conversion message in Streamlit.
5. **SHAP notice:** `LinearExplainer` subsamples the `200`-row background sample to `100` samples by default (`max_samples=100`).
6. **Batch response payload size:** Returning all 10,000 predictions with SHAP explanations in one response produces a `~12.89 MB` JSON payload (fast over local loopback; pagination would matter on slower networks).
7. **Local SQLite scope:** Designed for local Windows single-laptop V1.0 use. Multi-user production workloads require a client-server database, backups, and HTTPS.
8. **Environment variable loading:** `uvicorn` inherits env vars from the launching PowerShell window (`backend/main.py` does not call `load_dotenv()`).
9. **Out of V1.0 scope:** Automated customer contact, discounts/offers, retention campaigns, subscription cancellations, external telecom system integrations, and cloud deployment.

---

## 20. Pending Stakeholder Approvals

The following items are **not** formally approved and require stakeholder confirmation before operational / production use:

1. **Formal sign-off** on `BRD V1.1`, `FRD V1.2`, and `TDD V1.4`.
2. **Churn risk probability thresholds** for `Low Risk`, `Medium Risk`, and `High Risk` (current `0.33` / `0.66` values are configurable development defaults only).
3. **Quantitative ML acceptance targets** (including any decision on class weighting or decision-threshold tuning).
4. **Customer data retention and deletion policy** (database records currently have no automatic deletion schedule).
5. **Duplicate `customer_reference` handling rule** (current implementation uses the proposed first-occurrence-retained rule).
6. **Partial batch-processing rule** confirmation.
7. **Future production deployment requirements** (hosting, HTTPS, backups, availability, multi-user RDBMS, and governance).
