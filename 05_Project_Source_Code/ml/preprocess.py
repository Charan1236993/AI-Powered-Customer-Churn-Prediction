"""Dataset loading, column mapping, validation, and preprocessing pipeline.

Aligned with FRD V1.2 (Section 6.1, 7) and TDD V1.4 (Sections 8.1-8.4).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Mapping from standard IBM Telco CSV headers to approved internal column names.
SOURCE_TO_INTERNAL_COLUMNS: dict[str, str] = {
    "customerID": "customer_reference",
    "gender": "gender",
    "SeniorCitizen": "senior_citizen",
    "Partner": "partner",
    "Dependents": "dependents",
    "tenure": "tenure",
    "PhoneService": "phone_service",
    "MultipleLines": "multiple_lines",
    "InternetService": "internet_service",
    "OnlineSecurity": "online_security",
    "OnlineBackup": "online_backup",
    "DeviceProtection": "device_protection",
    "TechSupport": "tech_support",
    "StreamingTV": "streaming_tv",
    "StreamingMovies": "streaming_movies",
    "Contract": "contract",
    "PaperlessBilling": "paperless_billing",
    "PaymentMethod": "payment_method",
    "MonthlyCharges": "monthly_charges",
    "TotalCharges": "total_charges",
    "Churn": "churn",
}

IDENTIFIER_COLUMN = "customer_reference"
TARGET_COLUMN = "churn"

NUMERIC_FEATURES: list[str] = ["tenure", "monthly_charges", "total_charges"]
BINARY_INT_FEATURES: list[str] = ["senior_citizen"]
CATEGORICAL_FEATURES: list[str] = [
    "gender",
    "partner",
    "dependents",
    "phone_service",
    "multiple_lines",
    "internet_service",
    "online_security",
    "online_backup",
    "device_protection",
    "tech_support",
    "streaming_tv",
    "streaming_movies",
    "contract",
    "paperless_billing",
    "payment_method",
]

# Strictly the 19 approved predictive features (excludes identifier and target).
FEATURE_COLUMNS: list[str] = [*BINARY_INT_FEATURES, *NUMERIC_FEATURES, *CATEGORICAL_FEATURES]

ALLOWED_CATEGORIES: dict[str, frozenset[str]] = {
    "gender": frozenset({"Female", "Male"}),
    "partner": frozenset({"No", "Yes"}),
    "dependents": frozenset({"No", "Yes"}),
    "phone_service": frozenset({"No", "Yes"}),
    "multiple_lines": frozenset({"No", "No phone service", "Yes"}),
    "internet_service": frozenset({"DSL", "Fiber optic", "No"}),
    "online_security": frozenset({"No", "No internet service", "Yes"}),
    "online_backup": frozenset({"No", "No internet service", "Yes"}),
    "device_protection": frozenset({"No", "No internet service", "Yes"}),
    "tech_support": frozenset({"No", "No internet service", "Yes"}),
    "streaming_tv": frozenset({"No", "No internet service", "Yes"}),
    "streaming_movies": frozenset({"No", "No internet service", "Yes"}),
    "contract": frozenset({"Month-to-month", "One year", "Two year"}),
    "paperless_billing": frozenset({"No", "Yes"}),
    "payment_method": frozenset(
        {
            "Bank transfer (automatic)",
            "Credit card (automatic)",
            "Electronic check",
            "Mailed check",
        }
    ),
}

ALLOWED_TARGET_VALUES = frozenset({"Yes", "No"})
TARGET_TO_INT = {"No": 0, "Yes": 1}
INT_TO_TARGET = {0: "No", 1: "Yes"}


class DatasetValidationError(ValueError):
    """Raised when dataset loading, schema mapping, or value validation fails."""


def _canonicalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Rename standard IBM Telco headers to internal snake_case names."""
    rename_map: dict[str, str] = {}
    lookup_lower = {k.lower(): v for k, v in SOURCE_TO_INTERNAL_COLUMNS.items()}
    internal_lower = {v.lower(): v for v in SOURCE_TO_INTERNAL_COLUMNS.values()}

    for col in df.columns:
        raw_name = str(col).strip()
        key = raw_name.lower()
        if raw_name in SOURCE_TO_INTERNAL_COLUMNS:
            rename_map[col] = SOURCE_TO_INTERNAL_COLUMNS[raw_name]
        elif key in internal_lower:
            rename_map[col] = internal_lower[key]
        elif key in lookup_lower:
            rename_map[col] = lookup_lower[key]
        else:
            rename_map[col] = raw_name

    renamed = df.rename(columns=rename_map)
    if renamed.columns.duplicated().any():
        dups = renamed.columns[renamed.columns.duplicated()].tolist()
        raise DatasetValidationError(f"Duplicate columns detected after mapping: {dups}")
    return renamed


def load_raw_dataset(csv_path: Path | str) -> pd.DataFrame:
    """Load the Telco Customer Churn CSV while preserving blank TotalCharges strings."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")
    df = pd.read_csv(path, keep_default_na=True)
    if df.empty:
        raise DatasetValidationError("Dataset file is empty.")
    return df


def _parse_senior_citizen(series: pd.Series) -> pd.Series:
    """Validate and convert ``senior_citizen`` to integer 0/1."""
    if series.isna().any():
        bad_idx = series[series.isna()].index.tolist()
        raise DatasetValidationError(f"Missing senior_citizen values at rows: {bad_idx[:5]}")

    cleaned = series.astype(str).str.strip()
    numeric = pd.to_numeric(cleaned, errors="coerce")
    invalid_mask = numeric.isna() | (~numeric.isin([0, 1])) | ((numeric % 1) != 0)
    if invalid_mask.any():
        bad_vals = series[invalid_mask].unique().tolist()[:5]
        raise DatasetValidationError(
            f"Invalid senior_citizen values (expected 0 or 1): {bad_vals}"
        )
    return numeric.astype(int)


def _parse_tenure(series: pd.Series) -> pd.Series:
    """Validate and convert ``tenure`` to non-negative integer."""
    if series.isna().any():
        bad_idx = series[series.isna()].index.tolist()
        raise DatasetValidationError(f"Missing tenure values at rows: {bad_idx[:5]}")

    numeric = pd.to_numeric(series.astype(str).str.strip(), errors="coerce")
    invalid_mask = numeric.isna() | (numeric < 0) | ((numeric % 1) != 0)
    if invalid_mask.any():
        bad_vals = series[invalid_mask].unique().tolist()[:5]
        raise DatasetValidationError(
            f"Invalid tenure values (expected non-negative integers): {bad_vals}"
        )
    return numeric.astype(int)


def _parse_non_negative_float(series: pd.Series, column_name: str) -> pd.Series:
    """Validate and convert a numeric charge column to non-negative float."""
    if series.isna().any():
        bad_idx = series[series.isna()].index.tolist()
        raise DatasetValidationError(f"Missing {column_name} values at rows: {bad_idx[:5]}")

    numeric = pd.to_numeric(series.astype(str).str.strip(), errors="coerce")
    invalid_mask = numeric.isna() | (~np.isfinite(numeric)) | (numeric < 0.0)
    if invalid_mask.any():
        bad_vals = series[invalid_mask].unique().tolist()[:5]
        raise DatasetValidationError(
            f"Invalid {column_name} values (expected non-negative numbers): {bad_vals}"
        )
    return numeric.astype(float)


def _parse_total_charges(
    total_series: pd.Series,
    tenure_series: pd.Series,
    *,
    allow_blank_for_zero_tenure: bool,
) -> tuple[pd.Series, int]:
    """Explicitly handle blank/whitespace TotalCharges strings.

    In the IBM Telco dataset, 11 rows have blank ``TotalCharges`` and
    ``tenure == 0``. When ``allow_blank_for_zero_tenure`` is True, those rows
    are explicitly mapped to ``0.0`` and counted in the returned audit metadata.
    Blank values when ``tenure > 0`` are always rejected.
    """
    str_vals = total_series.fillna("").astype(str).str.strip()
    blank_mask = str_vals.eq("")
    blank_count = int(blank_mask.sum())

    if blank_count > 0:
        if not allow_blank_for_zero_tenure:
            raise DatasetValidationError(
                f"Found {blank_count} blank total_charges value(s)."
            )
        nonzero_tenure_blank = blank_mask & (tenure_series > 0)
        if nonzero_tenure_blank.any():
            bad_rows = total_series.index[nonzero_tenure_blank].tolist()[:5]
            raise DatasetValidationError(
                f"Blank total_charges found for customers with tenure > 0 at rows: {bad_rows}"
            )
        str_vals = str_vals.mask(blank_mask, "0.0")

    numeric = pd.to_numeric(str_vals, errors="coerce")
    invalid_mask = numeric.isna() | (~np.isfinite(numeric)) | (numeric < 0.0)
    if invalid_mask.any():
        bad_vals = total_series[invalid_mask].unique().tolist()[:5]
        raise DatasetValidationError(
            f"Invalid total_charges values (expected non-negative numbers): {bad_vals}"
        )
    return numeric.astype(float), blank_count


def map_and_clean_dataset(
    df: pd.DataFrame,
    *,
    require_target: bool = False,
    require_identifier: bool = False,
    allow_blank_total_charges_for_zero_tenure: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Map columns to internal names, validate values, and handle blank TotalCharges."""
    if df.empty:
        raise DatasetValidationError("Dataset is empty.")

    mapped = _canonicalize_column_names(df).copy()

    required = list(FEATURE_COLUMNS)
    if require_identifier:
        required.append(IDENTIFIER_COLUMN)
    if require_target:
        required.append(TARGET_COLUMN)

    missing = [col for col in required if col not in mapped.columns]
    if missing:
        raise DatasetValidationError(f"Missing required columns: {missing}")

    if IDENTIFIER_COLUMN in mapped.columns:
        ids = mapped[IDENTIFIER_COLUMN].fillna("").astype(str).str.strip()
        if require_identifier and ids.eq("").any():
            raise DatasetValidationError("Blank customer_reference values found.")
        mapped[IDENTIFIER_COLUMN] = ids

    mapped["senior_citizen"] = _parse_senior_citizen(mapped["senior_citizen"])
    mapped["tenure"] = _parse_tenure(mapped["tenure"])
    mapped["monthly_charges"] = _parse_non_negative_float(
        mapped["monthly_charges"], "monthly_charges"
    )
    mapped["total_charges"], coerced_blank_total_charges = _parse_total_charges(
        mapped["total_charges"],
        mapped["tenure"],
        allow_blank_for_zero_tenure=allow_blank_total_charges_for_zero_tenure,
    )

    for col in CATEGORICAL_FEATURES:
        if mapped[col].isna().any():
            raise DatasetValidationError(f"Missing values found in categorical column '{col}'.")
        cleaned = mapped[col].astype(str).str.strip()
        invalid_mask = ~cleaned.isin(ALLOWED_CATEGORIES[col])
        if invalid_mask.any():
            bad_vals = sorted(cleaned[invalid_mask].unique().tolist())[:5]
            raise DatasetValidationError(
                f"Unsupported values in '{col}': {bad_vals}. "
                f"Allowed: {sorted(ALLOWED_CATEGORIES[col])}"
            )
        mapped[col] = cleaned

    if TARGET_COLUMN in mapped.columns:
        if require_target and mapped[TARGET_COLUMN].isna().any():
            raise DatasetValidationError("Missing values found in target column 'churn'.")
        cleaned_target = mapped[TARGET_COLUMN].astype(str).str.strip()
        if require_target:
            invalid_target = ~cleaned_target.isin(ALLOWED_TARGET_VALUES)
            if invalid_target.any():
                bad_vals = sorted(cleaned_target[invalid_target].unique().tolist())[:5]
                raise DatasetValidationError(
                    f"Unsupported values in target column 'churn': {bad_vals}"
                )
        mapped[TARGET_COLUMN] = cleaned_target

    # Report metadata explicitly (never silently drop/modify records).
    duplicate_refs = (
        int(mapped[IDENTIFIER_COLUMN].duplicated().sum())
        if IDENTIFIER_COLUMN in mapped.columns
        else 0
    )
    summary: dict[str, Any] = {
        "row_count": int(len(mapped)),
        "duplicate_customer_references": duplicate_refs,
        "coerced_blank_total_charges_zero_tenure": coerced_blank_total_charges,
        "feature_columns": list(FEATURE_COLUMNS),
    }
    return mapped, summary


def extract_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return strictly the 19 approved predictive features (no identifier, no target)."""
    missing = [col for col in FEATURE_COLUMNS if col not in df.columns]
    if missing:
        raise DatasetValidationError(f"Missing feature columns: {missing}")
    return df[FEATURE_COLUMNS].copy()


def extract_target(df: pd.DataFrame) -> pd.Series:
    """Encode target ``churn`` ('No'/'Yes') as binary integer series (0/1)."""
    if TARGET_COLUMN not in df.columns:
        raise DatasetValidationError("Target column 'churn' is missing.")
    encoded = df[TARGET_COLUMN].map(TARGET_TO_INT)
    if encoded.isna().any():
        raise DatasetValidationError("Target column 'churn' contains unsupported values.")
    return encoded.astype(int)


def split_train_test(
    df: pd.DataFrame,
    *,
    test_size: float = 0.2,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Perform a stratified 80/20 split using a fixed random seed."""
    X = extract_features(df)
    y = extract_target(df)
    return train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=y,
    )


def build_preprocessor() -> ColumnTransformer:
    """Build unfitted preprocessing transformer (fit ONLY on training split)."""
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("bin", "passthrough", BINARY_INT_FEATURES),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )


def prepare_single_record(customer_data: dict[str, Any]) -> tuple[pd.DataFrame, str | None]:
    """Validate and prepare a single customer record for prediction.

    Explicitly excludes ``customer_reference``/``customerID`` and any
    ``churn``/``Churn`` field from the returned feature DataFrame.
    """
    if not isinstance(customer_data, dict) or not customer_data:
        raise DatasetValidationError("Customer input must be a non-empty dictionary.")

    raw_df = pd.DataFrame([customer_data])
    cleaned_df, _ = map_and_clean_dataset(
        raw_df,
        require_target=False,
        require_identifier=False,
        allow_blank_total_charges_for_zero_tenure=True,
    )
    customer_ref: str | None = None
    if IDENTIFIER_COLUMN in cleaned_df.columns:
        ref_val = str(cleaned_df[IDENTIFIER_COLUMN].iloc[0]).strip()
        customer_ref = ref_val if ref_val else None

    return extract_features(cleaned_df), customer_ref
