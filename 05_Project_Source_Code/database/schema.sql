-- SQLite Schema for AI-Powered Customer Churn Prediction & Retention System
-- Aligned with BRD V1.1, FRD V1.2, and TDD V1.4 (Section 6.2 & 6.3)
-- Note: Pending formal stakeholder approval of risk thresholds, data retention,
--       duplicate-record handling rule, and ML acceptance targets.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Table 1: users
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT    NOT NULL CHECK (length(trim(full_name)) > 0),
    username      TEXT    UNIQUE CHECK (username IS NULL OR length(trim(username)) > 0),
    email         TEXT    NOT NULL UNIQUE CHECK (length(trim(email)) > 0),
    password_hash TEXT    NOT NULL CHECK (length(trim(password_hash)) > 0),
    role          TEXT    NOT NULL CHECK (role IN ('MANAGER', 'RETENTION_EMPLOYEE')),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at    TEXT    NOT NULL,
    updated_at    TEXT    NOT NULL,
    created_by    INTEGER REFERENCES users(user_id),
    updated_by    INTEGER REFERENCES users(user_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower
    ON users(LOWER(email));

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_lower
    ON users(LOWER(username))
    WHERE username IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Table 2: customer_data
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customer_data (
    customer_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_reference TEXT    NOT NULL CHECK (length(trim(customer_reference)) > 0),
    gender             TEXT    NOT NULL,
    senior_citizen     INTEGER NOT NULL CHECK (senior_citizen IN (0, 1)),
    partner            TEXT    NOT NULL,
    dependents         TEXT    NOT NULL,
    tenure             INTEGER NOT NULL CHECK (tenure >= 0),
    phone_service      TEXT    NOT NULL,
    multiple_lines     TEXT    NOT NULL,
    internet_service   TEXT    NOT NULL,
    online_security    TEXT    NOT NULL,
    online_backup      TEXT    NOT NULL,
    device_protection  TEXT    NOT NULL,
    tech_support       TEXT    NOT NULL,
    streaming_tv       TEXT    NOT NULL,
    streaming_movies   TEXT    NOT NULL,
    contract           TEXT    NOT NULL,
    paperless_billing  TEXT    NOT NULL,
    payment_method     TEXT    NOT NULL,
    monthly_charges    REAL    NOT NULL CHECK (monthly_charges >= 0.0),
    total_charges      REAL    NOT NULL CHECK (total_charges >= 0.0),
    uploaded_by        INTEGER NOT NULL REFERENCES users(user_id),
    created_at         TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_customer_data_reference
    ON customer_data(customer_reference);

CREATE INDEX IF NOT EXISTS idx_customer_data_uploaded_by
    ON customer_data(uploaded_by);

-- ---------------------------------------------------------------------------
-- Table 3: upload_history
-- Validation equation:        total_records = valid_records + invalid_records
-- Final processing equation:  total_records = successful_records + failed_records
--   (enforced when upload_status reaches a final processing state)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS upload_history (
    upload_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id            INTEGER NOT NULL REFERENCES users(user_id),
    file_name          TEXT    NOT NULL CHECK (length(trim(file_name)) > 0),
    file_format        TEXT    NOT NULL CHECK (file_format IN ('CSV', 'XLSX')),
    file_size_bytes    INTEGER NOT NULL CHECK (file_size_bytes >= 0),
    total_records      INTEGER NOT NULL CHECK (total_records >= 0),
    valid_records      INTEGER NOT NULL CHECK (valid_records >= 0),
    invalid_records    INTEGER NOT NULL CHECK (invalid_records >= 0),
    successful_records INTEGER NOT NULL DEFAULT 0 CHECK (successful_records >= 0),
    failed_records     INTEGER NOT NULL DEFAULT 0 CHECK (failed_records >= 0),
    upload_status      TEXT    NOT NULL CHECK (
        upload_status IN (
            'UPLOADED',
            'VALIDATED',
            'VALIDATION_FAILED',
            'COMPLETED',
            'PARTIAL_SUCCESS',
            'FAILED'
        )
    ),
    uploaded_at        TEXT    NOT NULL,
    CHECK (total_records = valid_records + invalid_records),
    CHECK (
        upload_status NOT IN ('COMPLETED', 'PARTIAL_SUCCESS', 'FAILED')
        OR (total_records = successful_records + failed_records)
    )
);

CREATE INDEX IF NOT EXISTS idx_upload_history_user_id
    ON upload_history(user_id);

-- ---------------------------------------------------------------------------
-- Table 4: prediction_history
-- Internal predicted_class stores 'Yes' or 'No'; UI/API display maps to
-- 'Churn' / 'No Churn' per FR-007 and TDD Section 8.3.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS prediction_history (
    prediction_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id        INTEGER NOT NULL REFERENCES customer_data(customer_id),
    customer_reference TEXT    NOT NULL CHECK (length(trim(customer_reference)) > 0),
    user_id            INTEGER NOT NULL REFERENCES users(user_id),
    predicted_class    TEXT    NOT NULL CHECK (predicted_class IN ('Yes', 'No')),
    churn_probability  REAL    NOT NULL CHECK (churn_probability >= 0.0 AND churn_probability <= 1.0),
    risk_category      TEXT    NOT NULL CHECK (risk_category IN ('Low', 'Medium', 'High')),
    explanation        TEXT    NOT NULL,
    model_version      TEXT    NOT NULL CHECK (length(trim(model_version)) > 0),
    batch_id           INTEGER REFERENCES upload_history(upload_id),
    prediction_date    TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_prediction_history_customer_id
    ON prediction_history(customer_id);

CREATE INDEX IF NOT EXISTS idx_prediction_history_user_id
    ON prediction_history(user_id);

CREATE INDEX IF NOT EXISTS idx_prediction_history_batch_id
    ON prediction_history(batch_id);

CREATE INDEX IF NOT EXISTS idx_prediction_history_reference
    ON prediction_history(customer_reference);

CREATE INDEX IF NOT EXISTS idx_prediction_history_date
    ON prediction_history(prediction_date);

-- ---------------------------------------------------------------------------
-- Table 5: model_metrics (standalone table; no direct FK to users/customers)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS model_metrics (
    metric_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name         TEXT    NOT NULL CHECK (length(trim(model_name)) > 0),
    model_version      TEXT    NOT NULL CHECK (length(trim(model_version)) > 0),
    accuracy           REAL    NOT NULL CHECK (accuracy >= 0.0 AND accuracy <= 1.0),
    precision          REAL    NOT NULL CHECK (precision >= 0.0 AND precision <= 1.0),
    recall             REAL    NOT NULL CHECK (recall >= 0.0 AND recall <= 1.0),
    f1_score           REAL    NOT NULL CHECK (f1_score >= 0.0 AND f1_score <= 1.0),
    roc_auc            REAL    NOT NULL CHECK (roc_auc >= 0.0 AND roc_auc <= 1.0),
    confusion_matrix   TEXT    NOT NULL,
    evaluation_dataset TEXT    NOT NULL CHECK (length(trim(evaluation_dataset)) > 0),
    evaluation_method  TEXT    NOT NULL CHECK (length(trim(evaluation_method)) > 0),
    evaluation_date    TEXT    NOT NULL,
    is_selected        INTEGER NOT NULL DEFAULT 0 CHECK (is_selected IN (0, 1))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_model_metrics_single_selected
    ON model_metrics(is_selected)
    WHERE is_selected = 1;

-- ---------------------------------------------------------------------------
-- Table 6: user_audit_logs
-- Passwords, password hashes, and tokens must NEVER be stored in details.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_audit_logs (
    audit_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id    INTEGER NOT NULL REFERENCES users(user_id),
    target_user_id   INTEGER NOT NULL REFERENCES users(user_id),
    action           TEXT    NOT NULL CHECK (
        action IN (
            'CREATE_USER',
            'UPDATE_USER',
            'ROLE_CHANGE',
            'PASSWORD_RESET',
            'DEACTIVATE_USER'
        )
    ),
    details          TEXT    NOT NULL,
    action_timestamp TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_user_audit_logs_actor
    ON user_audit_logs(actor_user_id);

CREATE INDEX IF NOT EXISTS idx_user_audit_logs_target
    ON user_audit_logs(target_user_id);

CREATE INDEX IF NOT EXISTS idx_user_audit_logs_timestamp
    ON user_audit_logs(action_timestamp);

-- ---------------------------------------------------------------------------
-- Table 7: revoked_tokens
-- Stores revoked JWT 'jti' identifiers only; raw tokens are NEVER stored.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS revoked_tokens (
    revocation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_id      TEXT    NOT NULL UNIQUE CHECK (length(trim(token_id)) > 0),
    user_id       INTEGER NOT NULL REFERENCES users(user_id),
    revoked_at    TEXT    NOT NULL,
    expires_at    TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_revoked_tokens_user_id
    ON revoked_tokens(user_id);

CREATE INDEX IF NOT EXISTS idx_revoked_tokens_expires_at
    ON revoked_tokens(expires_at);
