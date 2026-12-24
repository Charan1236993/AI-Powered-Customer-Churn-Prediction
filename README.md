# AI-Powered Customer Churn Prediction & Retention System

A full-stack, role-based **decision-support application** for telecommunications customer churn analysis, combining a **React + TypeScript + Vite** frontend, a **FastAPI** backend, a **SQLite** database, **Scikit-learn / XGBoost** machine learning models, **SHAP** explainability, an optional local **Ollama** LLM assistant, and the original **Streamlit** legacy frontend.

> **Decision-Support Notice:** This system provides churn probability estimates, model-contributing factor explanations, and optional informational AI summaries to assist authorized staff. It does **not** automatically approve or reject customers, cancel subscriptions, contact customers, issue discounts or offers, or execute retention campaigns. All final retention decisions remain with authorized human employees.

---

## Key Features

- **Role-Based Workspaces:** Separate Manager and Retention Employee workspaces backed by server-side RBAC.
- **Customer Dataset Upload & Validation:** CSV (`.csv`) and Excel (`.xlsx`) upload validation up to **10 MB** and **10,000 rows**, blank `TotalCharges` handling (`tenure == 0` only), first-occurrence duplicate `customer_reference` rule *(pending approval)*, and temporary staging deleted automatically in a `finally` block.
- **Single & Batch Churn Predictions:** Predict churn risk for individual customers or validated upload batches using partial-safe processing (`COMPLETED`, `PARTIAL_SUCCESS`, `FAILED`).
- **Explainable Predictions (SHAP):** Top-`k` contributing features with raw values, signed SHAP impact, direction (`increases_churn_risk`, `decreases_churn_risk`, `neutral`), and an explicit non-causal disclaimer.
- **Management Dashboard, Analytics & Reports:** KPI cards, churn/risk distribution, contract/tenure/internet service/payment method breakdowns, daily trends, upload summaries, and offline model evaluation comparison (explicitly separated from live churn rates).
- **Prediction History & Ownership Controls:** Filtered and paginated prediction history — Managers see application-wide records; Retention Employees see only their own records.
- **User Administration & Audit Logging (Manager only):** Account creation, profile/role updates, deactivation with safety guards (no self-deactivation, no last-active-Manager lockout), and transactional non-sensitive audit logs.
- **Optional Local AI Assistant (Ollama):** Plain-English explanations, batch summaries, and executive briefings proxied exclusively through FastAPI to a local loopback Ollama runtime.

---

## Architecture Overview

```text
React + TypeScript + Vite (frontend_react/, :5173 dev)   ──► Vite /api proxy ──┐
Streamlit Legacy UI       (frontend/, :8501)            ──────────────────────┼──► FastAPI Backend (backend/, :8000)
                                                                              │       ├── Auth / JWT HS256 / Argon2 / RBAC
                                                                              │       ├── Services (upload, prediction, user, audit)
                                                                              │       ├── SQLite (database/, 7 tables, FK=ON)
                                                                              │       ├── ML + SHAP (ml/, saved_models/)
                                                                              │       └── Ollama Proxy (/ai/* -> 127.0.0.1:11434)
```

- **React frontend never talks directly to SQLite or Ollama.** All requests go through the centralized Axios service layer (`frontend_react/src/services/`).
- **JWT tokens stay strictly in memory** inside the React client (never written to `localStorage` or `sessionStorage`).
- **FastAPI is the single security authority:** every protected request verifies signature, algorithm (`HS256`), expiry, `jti` revocation in `revoked_tokens`, and reloads live `role` and `is_active` from SQLite.

---

## Technology Stack

| Layer | Technology |
| :--- | :--- |
| Primary Frontend | React `19.3.1`, TypeScript `~7.1.2`, Vite `8.4.6`, Axios `1.23.0`, React Router `7.18.8`, `oxlint` `1.98.0`, CSS |
| Legacy Frontend | Python `3.12`, Streamlit, `requests` |
| Backend API | FastAPI, Uvicorn, Pydantic, `httpx`, `python-multipart` |
| Authentication & Security | Argon2 (`argon2-cffi`), JWT `HS256` (`PyJWT`), DB-backed `jti` revocation |
| Database | SQLite (`sqlite3`, explicit transactions + per-row `SAVEPOINT`, `PRAGMA foreign_keys = ON`) |
| ML & Explainability | `pandas`, `numpy`, `scikit-learn`, `xgboost`, `shap`, `joblib`, `openpyxl` |
| Local LLM (Optional) | Ollama (`llama3.2:3b` primary, `llama3.2:1b` fallback, loopback HTTP API) |
| Testing | `pytest`, `httpx` (`TestClient`), isolated temporary SQLite databases |

---

## User Roles

| Internal Role | Display Name | React Workspace Routes |
| :--- | :--- | :--- |
| `MANAGER` | Manager | `/manager/dashboard`, `/manager/reports`, `/manager/model-metrics`, `/manager/predictions`, `/manager/users`, `/manager/audit-logs` |
| `RETENTION_EMPLOYEE` | Customer Retention Employee | `/employee/upload`, `/employee/predict-single`, `/employee/predict-batch`, `/employee/results`, `/employee/explanations`, `/employee/predictions` |

*(Note: FastAPI and the Streamlit legacy UI allow `MANAGER` accounts to call upload and prediction endpoints as well. In the React UI, `/employee/*` routes are currently restricted to `RETENTION_EMPLOYEE` for strict workspace separation.)*

---

## Machine Learning & SHAP Explainability

- **Algorithms compared:** `LogisticRegression`, `RandomForest`, and `XGBoost` (`05_Project_Source_Code/ml/train_model.py`).
- **Evaluation method:** `80/20` stratified split (`random_state=42`); preprocessing (`StandardScaler` + `OneHotEncoder(handle_unknown="ignore")`) fitted strictly on the training split. `customerID` and `Churn` target are excluded from the 19 predictive features.
- **Selection rule:** Highest **Recall**, with F1-score and ROC-AUC as tie-breakers (formal business acceptance thresholds remain **Pending Business Approval**).
- **Offline test results (1,409 held-out IBM Telco rows):**
  - `LogisticRegression` `v1.0.0` *(selected)* — Accuracy `0.805536`, Precision `0.657233`, Recall `0.558824`, F1 `0.604046`, ROC-AUC `0.841957`
  - `XGBoost` `v1.0.0` — Accuracy `0.807665`, Precision `0.665595`, Recall `0.553476`, F1 `0.604380`, ROC-AUC `0.846666`
  - `RandomForest` `v1.0.0` — Accuracy `0.783534`, Precision `0.616162`, Recall `0.489305`, F1 `0.545455`, ROC-AUC `0.820772`
- **SHAP:** Uses `LinearExplainer` (Logistic Regression) or `TreeExplainer` (tree models). **Explanations reflect model feature contributions and do not establish proof of causation.**
- **Risk tiers:** `Low`, `Medium`, `High` using configurable `RISK_THRESHOLD_LOW` (`0.33`) and `RISK_THRESHOLD_HIGH` (`0.66`) — development defaults marked **Pending Business Approval**.

---

## Local Ollama LLM Integration (Optional)

Proxied exclusively through FastAPI (`/ai/status`, `/ai/explain`, `/ai/batch-summary`, `/ai/manager-summary`):

- Defaults to **loopback only** (`http://127.0.0.1:11434`). Non-loopback hosts are rejected unless `OLLAMA_ALLOW_REMOTE=1`.
- Uses `llama3.2:3b` as the primary model with automatic fallback to `llama3.2:1b` if the primary model is unavailable.
- **No customer identifiers, names, emails, or credentials** are included in prompts.
- **Strict guardrail:** Ollama outputs are informational only and **never** alter `predicted_class`, `churn_probability`, `risk_category`, thresholds, or database records.
- Unavailable, timeout, and malformed Ollama responses map safely to HTTP `503`, `504`, and `502` without breaking ML workflows.

---

## Files Excluded from the Public Repository

To protect privacy, security, and licensing boundaries, the following local artifacts are **not** included in this repository (excluded via root `.gitignore`):

- SQLite database files (`05_Project_Source_Code/database/churn_prediction.db`, `*.db`, `*.sqlite*`, WAL/SHM, backups) — contain user accounts, hashes, audit logs, and runtime prediction records.
- Uploaded/staged customer files (`05_Project_Source_Code/data/_staging/*`).
- Local trained model binaries (`05_Project_Source_Code/saved_models/*.joblib`) — reproduce locally using `ml/train_model.py`.
- Public dataset CSV (`05_Project_Source_Code/data/Telco-Customer-Churn.csv`) — download directly from the upstream source documented in `05_Project_Source_Code/data/DATASET_SOURCE.md`.
- Environment/secret files (`.env`, `.env.*`), Python `.venv/`, `node_modules/`, `dist/`, caches, logs, and local scripts.

---

## Project Directory Structure

```text
Customer_Churn_Prediction_Project/
├── .gitignore
├── README.md
├── 01_BRD/                         # Business Requirements Document (V1.1)
├── 02_FRD/                         # Functional Requirements Document (V1.2)
├── 03_Technical_Design/            # Technical Design Document (V1.4)
├── 04_Testing/                     # Automated pytest suite & RTM
│   ├── Requirements_Traceability_Matrix.md
│   └── test_*.py
├── 05_Project_Source_Code/
│   ├── backend/                    # FastAPI app, auth, RBAC, routes, services
│   │   ├── routes/                 # auth, users, audit_logs, customers, predictions, dashboard, model, ai
│   │   └── services/               # user, audit, upload, prediction, ollama
│   ├── data/
│   │   └── DATASET_SOURCE.md       # IBM Telco dataset provenance & checksum
│   ├── database/                   # schema.sql, db_connection.py, models.py (DB excluded)
│   ├── frontend/                   # Legacy Streamlit UI
│   ├── frontend_react/             # React + TypeScript + Vite frontend
│   ├── ml/                         # preprocess.py, train_model.py, predict.py, explainability.py
│   ├── saved_models/               # Local target for joblib bundle (excluded)
│   ├── README.md                   # Detailed technical & backend reference
│   └── requirements.txt
└── 06_Presentation/
```

---

## Quick Start (Windows PowerShell)

All commands assume you start from the cloned repository root:

```powershell
Set-Location <path-to-repository>\Customer_Churn_Prediction_Project
```

### 1. Create Python 3.12 Virtual Environment & Install Dependencies

```powershell
py -3.12 -m venv 05_Project_Source_Code\.venv
05_Project_Source_Code\.venv\Scripts\python.exe -m pip install -r 05_Project_Source_Code\requirements.txt
```

### 2. Download the Dataset & Train the Local Model

Download `Telco-Customer-Churn.csv` from the upstream URL listed in `05_Project_Source_Code/data/DATASET_SOURCE.md` into `05_Project_Source_Code/data/Telco-Customer-Churn.csv`, verify its SHA-256 checksum, then initialize the DB and train the model:

```powershell
05_Project_Source_Code\.venv\Scripts\python.exe 05_Project_Source_Code\ml\train_model.py
```

*(Training compares Logistic Regression, Random Forest, and XGBoost, saves `05_Project_Source_Code/saved_models/churn_model_bundle.joblib`, and populates `model_metrics` in SQLite.)*

### 3. Initialize the Database & Create the First Manager Account

FastAPI automatically initializes `database/schema.sql` on startup, or you can run it directly:

```powershell
05_Project_Source_Code\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, '05_Project_Source_Code'); from database.db_connection import init_db; print(init_db())"
```

Provision the one-time initial `MANAGER` account (prompts securely via `getpass`; permanently disabled once any `MANAGER` row exists):

```powershell
05_Project_Source_Code\.venv\Scripts\python.exe 05_Project_Source_Code\backend\bootstrap_manager.py
```

### 4. Configure Environment Variables & Start FastAPI Backend

`backend/main.py` does not call `load_dotenv()`, so export variables in the PowerShell session starting `uvicorn`:

```powershell
$bytes = New-Object byte[] 32
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$env:JWT_SECRET_KEY = ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
Remove-Variable bytes

05_Project_Source_Code\.venv\Scripts\uvicorn.exe backend.main:app --app-dir 05_Project_Source_Code --host 127.0.0.1 --port 8000
```

OpenAPI interactive docs: `http://127.0.0.1:8000/docs`

### 5. Install & Start the React Frontend (Terminal 2)

```powershell
Set-Location <path-to-repository>\Customer_Churn_Prediction_Project\05_Project_Source_Code\frontend_react
npm install
npm run dev
```

Open: `http://127.0.0.1:5173` (Vite proxies `/api/*` to `http://127.0.0.1:8000`).

### 6. Optional — Configure Local Ollama

Install Ollama locally and pull the configured models:

```powershell
ollama pull llama3.2:3b
ollama pull llama3.2:1b
```

Optional FastAPI environment overrides:

- `OLLAMA_BASE_URL` (default: `http://127.0.0.1:11434`)
- `OLLAMA_PRIMARY_MODEL` (default: `llama3.2:3b`)
- `OLLAMA_FALLBACK_MODEL` (default: `llama3.2:1b`)
- `OLLAMA_TIMEOUT_SECONDS` (default: `45.0`)
- `OLLAMA_ALLOW_REMOTE` (unset/loopback enforced; set to `1` only to allow non-loopback endpoints)

### 7. Optional — Start the Legacy Streamlit Frontend

```powershell
05_Project_Source_Code\.venv\Scripts\streamlit.exe run 05_Project_Source_Code\frontend\app.py --server.address 127.0.0.1 --server.port 8501
```

---

## Testing & Verification

### Backend Automated Tests (Isolated Temporary SQLite Databases)

```powershell
05_Project_Source_Code\.venv\Scripts\python.exe -m pytest 04_Testing -v
```

Latest verified test run: **`73 passed, 0 failed, 0 skipped, 2 non-blocking warnings`** (`57.76s`), covering database integrity, Argon2/JWT auth, user administration, transactional audit logs, RBAC permissions, upload validation, ML/SHAP pipeline, batch/single predictions, performance benchmarks, Streamlit helpers, and mocked Ollama integration tests.

### React Frontend Build & Lint

```powershell
Set-Location <path-to-repository>\Customer_Churn_Prediction_Project\05_Project_Source_Code\frontend_react
npm run build
npm run lint
```

Latest verified frontend checks: production build **passed** (`0` errors) and `oxlint` **passed** (`0` errors, `2` non-blocking Fast Refresh warnings on context exports).

---

## Security & Data Privacy Notes

- No hardcoded JWT secrets, default passwords, or `.env` files are stored in the repository.
- Passwords use Argon2 hashing; audit logs recursively reject secret keys; raw JWTs are never stored (only `jti` identifiers in `revoked_tokens`).
- React holds JWTs and session prediction outputs strictly in memory (cleared on logout/reload).
- Ollama requests are loopback-only by default and exclude customer identifiers.
- Configure HTTPS/TLS, reverse-proxy routing, login rate limiting, automated DB backups, and a client-server database before any non-local deployment.

---

## Known Limitations & Pending Approvals

- **No automated React unit/E2E test suite** (only TypeScript build, `oxlint`, and static security scans have been run on `frontend_react/`).
- **Live browser UAT & live Ollama `/api/generate` end-to-end tests** remain to be completed against running local services (`check_ollama_status()` reachability was verified with `llama3.2:3b`).
- **No `GET /health` endpoint** and **no `CORSMiddleware`** (dev uses Vite proxy; production builds need a reverse proxy or explicit CORS).
- **No automatic `load_dotenv()` call** in `backend/main.py` and **no scheduled startup call** for `cleanup_expired_revoked_tokens()`.
- **SQLite single-file deployment** is intended for local Windows demonstration/evaluation, not multi-user production concurrency.
- **Pending stakeholder approvals:** formal BRD/FRD/TDD sign-off, `Low`/`Medium`/`High` risk thresholds (`0.33`/`0.66` dev defaults), quantitative ML acceptance targets, data retention policy, first-occurrence duplicate handling rule, partial batch-processing rule, upstream IBM dataset license verification, and public-use permission for any third-party branding assets (e.g., `frontend_react/public/mouritech-logo.png`).

For detailed API contracts, environment variables, offline model matrices, and benchmark tables, see [05_Project_Source_Code/README.md](05_Project_Source_Code/README.md).
