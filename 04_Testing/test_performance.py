"""Module 6 performance benchmarks (PT-001 through PT-005).

Measured strictly against isolated temporary SQLite databases and temporary
upload staging directories. The live project database and running servers are
NEVER accessed, modified, or restarted.

Proposed Version 1.0 targets (BRD Section 7.1, TDD Section 15.5):
- PT-001: POST /auth/login                           <  3.0 s
- PT-002: GET  /dashboard/summary                    <  5.0 s
- PT-003: POST /predict/single (with SHAP)           <  3.0 s
- PT-004: POST /predict/batch (10,000 rows + SHAP)   < 60.0 s
- PT-005: POST /customers/upload (10,000 CSV / XLSX) < 15.0 s

Run with ``pytest 04_Testing/test_performance.py -v -s`` to view full timings.
"""

from __future__ import annotations

import io
import os
import statistics
import sys
import time
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = PROJECT_ROOT / "05_Project_Source_Code"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from backend.bootstrap_manager import bootstrap_initial_manager
from backend.main import create_app
from backend.services.upload_service import (
    DEFAULT_STAGING_DIR,
    UploadFormat,
    delete_staged_file,
    get_staging_dir,
)
from backend.services.user_service import create_user
from database.db_connection import DEFAULT_DB_PATH, get_connection, get_db_path, init_db
from database.models import UserRole
from ml.train_model import DEFAULT_DATASET_PATH, save_metrics_to_db

BATCH_ROW_COUNT = 10_000
TARGET_PT001_LOGIN = 3.0
TARGET_PT002_DASHBOARD = 5.0
TARGET_PT003_SINGLE = 3.0
TARGET_PT004_BATCH = 60.0
TARGET_PT005_VALIDATION = 15.0


def _summarize(label: str, timings: list[float], target: float, *, cold: float | None = None) -> dict:
    avg_s = statistics.fmean(timings)
    med_s = statistics.median(timings)
    max_s = max(timings)
    status = "PASS" if max_s < target else "FAIL"
    cold_str = f"{cold:.4f}s" if cold is not None else "n/a"
    print(
        f"\n[PERF] {label} | target < {target:.1f}s | count={len(timings)} | "
        f"cold={cold_str} | avg={avg_s:.4f}s | median={med_s:.4f}s | max={max_s:.4f}s | "
        f"status={status}"
    )
    return {
        "count": len(timings),
        "cold": cold,
        "avg": avg_s,
        "median": med_s,
        "max": max_s,
        "target": target,
        "status": status,
    }


def _build_10k_dataframe() -> pd.DataFrame:
    """Derive 10,000 valid unique-reference rows from the real IBM Telco dataset."""
    base_df = pd.read_csv(DEFAULT_DATASET_PATH, dtype=str, keep_default_na=False)
    if "Churn" in base_df.columns:
        base_df = base_df.drop(columns=["Churn"])
    reps = (BATCH_ROW_COUNT // len(base_df)) + 1
    expanded = pd.concat([base_df] * reps, ignore_index=True).iloc[:BATCH_ROW_COUNT].copy()
    expanded["customerID"] = [f"PERF-{i + 1:05d}" for i in range(BATCH_ROW_COUNT)]
    return expanded


@pytest.fixture(scope="module")
def perf_env(tmp_path_factory: pytest.TempPathFactory):
    """Module-scoped isolated DB, staging dir, temp files, and TestClient."""
    tmp_dir = tmp_path_factory.mktemp("churn_perf_isolated")
    db_path = (tmp_dir / "perf_test.db").resolve()
    staging_dir = (tmp_dir / "staging").resolve()
    staging_dir.mkdir(parents=True, exist_ok=True)

    old_env = {
        k: os.environ.get(k)
        for k in ("CHURN_DB_PATH", "CHURN_UPLOAD_STAGING_DIR", "JWT_SECRET_KEY", "JWT_EXPIRE_MINUTES")
    }
    ephemeral_pw = os.urandom(12).hex() + "Aa1!"
    ephemeral_secret = os.urandom(32).hex()

    os.environ["CHURN_DB_PATH"] = str(db_path)
    os.environ["CHURN_UPLOAD_STAGING_DIR"] = str(staging_dir)
    os.environ["JWT_SECRET_KEY"] = ephemeral_secret
    os.environ["JWT_EXPIRE_MINUTES"] = "60"

    # Hard safety guards: prove live DB and live staging dir CANNOT be selected.
    assert get_db_path().resolve() == db_path
    assert get_db_path().resolve() != DEFAULT_DB_PATH.resolve()
    assert get_staging_dir().resolve() == staging_dir
    assert get_staging_dir().resolve() != DEFAULT_STAGING_DIR.resolve()

    init_db(db_path)
    mgr = bootstrap_initial_manager(
        full_name="Perf Manager",
        email="perf.mgr@local.invalid",
        password=ephemeral_pw,
        db_path=db_path,
    )
    conn = get_connection(db_path)
    try:
        create_user(
            conn,
            actor=mgr,
            full_name="Perf Employee",
            email="perf.emp@local.invalid",
            password=ephemeral_pw,
            role=UserRole.RETENTION_EMPLOYEE,
        )
    finally:
        conn.close()

    save_metrics_to_db(
        comparison={
            "LogisticRegression": {
                "accuracy": 0.805536,
                "precision": 0.657233,
                "recall": 0.558824,
                "f1_score": 0.604046,
                "roc_auc": 0.841957,
                "confusion_matrix": [[926, 109], [165, 209]],
            }
        },
        selected_model_name="LogisticRegression",
        db_path=db_path,
    )

    df_10k = _build_10k_dataframe()
    csv_path = tmp_dir / "telco_10k.csv"
    xlsx_path = tmp_dir / "telco_10k.xlsx"
    csv_bytes = df_10k.to_csv(index=False).encode("utf-8")
    csv_path.write_bytes(csv_bytes)

    xlsx_buf = io.BytesIO()
    df_10k.to_excel(xlsx_buf, index=False, engine="openpyxl")
    xlsx_bytes = xlsx_buf.getvalue()
    xlsx_path.write_bytes(xlsx_bytes)

    single_payload = df_10k.iloc[0].to_dict()

    client = TestClient(create_app())
    mgr_login = client.post(
        "/auth/login",
        json={"identifier": "perf.mgr@local.invalid", "password": ephemeral_pw},
    )
    assert mgr_login.status_code == 200
    mgr_headers = {"Authorization": f"Bearer {mgr_login.json()['access_token']}"}

    emp_login = client.post(
        "/auth/login",
        json={"identifier": "perf.emp@local.invalid", "password": ephemeral_pw},
    )
    assert emp_login.status_code == 200
    emp_headers = {"Authorization": f"Bearer {emp_login.json()['access_token']}"}

    try:
        yield {
            "db_path": db_path,
            "staging_dir": staging_dir,
            "client": client,
            "ephemeral_pw": ephemeral_pw,
            "mgr_headers": mgr_headers,
            "emp_headers": emp_headers,
            "csv_bytes": csv_bytes,
            "xlsx_bytes": xlsx_bytes,
            "single_payload": single_payload,
        }
    finally:
        for leftover in staging_dir.iterdir():
            if leftover.is_file():
                try:
                    leftover.unlink()
                except OSError:
                    pass
        for key, value in old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def test_pt001_login_performance(perf_env) -> None:
    client: TestClient = perf_env["client"]
    pw: str = perf_env["ephemeral_pw"]

    timings: list[float] = []
    for _ in range(6):
        t0 = time.perf_counter()
        resp = client.post(
            "/auth/login",
            json={"identifier": "perf.emp@local.invalid", "password": pw},
        )
        elapsed = time.perf_counter() - t0
        assert resp.status_code == 200
        timings.append(elapsed)

    stats = _summarize("PT-001 POST /auth/login", timings, TARGET_PT001_LOGIN, cold=timings[0])
    assert stats["max"] < TARGET_PT001_LOGIN


def test_pt005a_upload_validation_10k_csv(perf_env) -> None:
    client: TestClient = perf_env["client"]
    headers = perf_env["emp_headers"]
    csv_bytes: bytes = perf_env["csv_bytes"]
    print(f"\n[INFO] 10,000-row CSV size: {len(csv_bytes):,} bytes ({len(csv_bytes)/(1024*1024):.2f} MB)")

    timings: list[float] = []
    for _ in range(3):
        upload_id = None
        try:
            t0 = time.perf_counter()
            resp = client.post(
                "/customers/upload",
                headers=headers,
                files={"file": ("telco_10k.csv", csv_bytes, "text/csv")},
            )
            elapsed = time.perf_counter() - t0
            assert resp.status_code == 200, resp.text
            body = resp.json()
            upload_id = body["upload_id"]
            assert body["total_records"] == BATCH_ROW_COUNT
            assert body["valid_records"] == BATCH_ROW_COUNT
            assert body["invalid_records"] == 0
            timings.append(elapsed)
        finally:
            if upload_id is not None:
                delete_staged_file(upload_id, UploadFormat.CSV)

    stats = _summarize("PT-005a POST /customers/upload (10k CSV)", timings, TARGET_PT005_VALIDATION, cold=timings[0])
    assert stats["max"] < TARGET_PT005_VALIDATION


def test_pt005b_upload_validation_10k_xlsx(perf_env) -> None:
    client: TestClient = perf_env["client"]
    headers = perf_env["emp_headers"]
    xlsx_bytes: bytes = perf_env["xlsx_bytes"]
    print(f"\n[INFO] 10,000-row XLSX size: {len(xlsx_bytes):,} bytes ({len(xlsx_bytes)/(1024*1024):.2f} MB)")

    timings: list[float] = []
    for _ in range(3):
        upload_id = None
        try:
            t0 = time.perf_counter()
            resp = client.post(
                "/customers/upload",
                headers=headers,
                files={
                    "file": (
                        "telco_10k.xlsx",
                        xlsx_bytes,
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
            )
            elapsed = time.perf_counter() - t0
            assert resp.status_code == 200, resp.text
            body = resp.json()
            upload_id = body["upload_id"]
            assert body["total_records"] == BATCH_ROW_COUNT
            assert body["valid_records"] == BATCH_ROW_COUNT
            assert body["invalid_records"] == 0
            timings.append(elapsed)
        finally:
            if upload_id is not None:
                delete_staged_file(upload_id, UploadFormat.XLSX)

    stats = _summarize("PT-005b POST /customers/upload (10k XLSX)", timings, TARGET_PT005_VALIDATION, cold=timings[0])
    assert stats["max"] < TARGET_PT005_VALIDATION


def test_pt003_single_prediction_performance(perf_env) -> None:
    client: TestClient = perf_env["client"]
    headers = perf_env["emp_headers"]
    payload: dict = perf_env["single_payload"]

    timings: list[float] = []
    for idx in range(6):
        rec = dict(payload, customerID=f"PT3-{idx:03d}")
        t0 = time.perf_counter()
        resp = client.post(
            "/predict/single?include_explanation=true&top_k=5",
            headers=headers,
            json=rec,
        )
        elapsed = time.perf_counter() - t0
        assert resp.status_code == 200, resp.text
        timings.append(elapsed)

    stats = _summarize("PT-003 POST /predict/single (with SHAP)", timings, TARGET_PT003_SINGLE, cold=timings[0])
    assert stats["max"] < TARGET_PT003_SINGLE


def test_pt004_batch_prediction_10k_rows(perf_env) -> None:
    client: TestClient = perf_env["client"]
    headers = perf_env["emp_headers"]
    csv_bytes: bytes = perf_env["csv_bytes"]
    staging_dir: Path = perf_env["staging_dir"]

    # Upload separately (not included in PT-004 batch-prediction timing).
    up = client.post(
        "/customers/upload",
        headers=headers,
        files={"file": ("telco_10k_batch.csv", csv_bytes, "text/csv")},
    )
    assert up.status_code == 200, up.text
    upload_id = up.json()["upload_id"]

    t0 = time.perf_counter()
    resp = client.post(
        "/predict/batch",
        headers=headers,
        json={"upload_id": upload_id, "include_explanation": True, "top_k": 5},
    )
    elapsed = time.perf_counter() - t0
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["upload_status"] == "COMPLETED"
    assert body["successful_records"] == BATCH_ROW_COUNT
    assert body["failed_records"] == 0
    assert list(staging_dir.iterdir()) == []

    stats = _summarize("PT-004 POST /predict/batch (10k rows + SHAP + DB)", [elapsed], TARGET_PT004_BATCH, cold=elapsed)
    assert stats["max"] < TARGET_PT004_BATCH


def test_pt002_dashboard_summary_performance(perf_env) -> None:
    client: TestClient = perf_env["client"]
    headers = perf_env["mgr_headers"]
    db_path: Path = perf_env["db_path"]

    conn = get_connection(db_path)
    try:
        row_count = conn.execute("SELECT COUNT(*) FROM prediction_history").fetchone()[0]
    finally:
        conn.close()
    print(f"\n[INFO] Dashboard query running over {row_count:,} stored predictions")

    timings: list[float] = []
    for _ in range(5):
        t0 = time.perf_counter()
        resp = client.get("/dashboard/summary", headers=headers)
        elapsed = time.perf_counter() - t0
        assert resp.status_code == 200, resp.text
        assert resp.json()["total_predictions"] == row_count
        timings.append(elapsed)

    stats = _summarize("PT-002 GET /dashboard/summary (populated DB)", timings, TARGET_PT002_DASHBOARD, cold=timings[0])
    assert stats["max"] < TARGET_PT002_DASHBOARD
