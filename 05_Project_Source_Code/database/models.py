"""Database record models, constants, and label mappings.

Aligned with FRD V1.2 and TDD V1.4. Note that risk threshold cutoffs are NOT
hardcoded here because they remain pending formal Business Sponsor approval.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from enum import Enum
from typing import Any


class UserRole(str, Enum):
    """Standardized internal role identifiers (FRD Section 3, TDD Section 7.4)."""

    MANAGER = "MANAGER"
    RETENTION_EMPLOYEE = "RETENTION_EMPLOYEE"


ROLE_DISPLAY_NAMES: dict[UserRole, str] = {
    UserRole.MANAGER: "Manager",
    UserRole.RETENTION_EMPLOYEE: "Customer Retention Employee",
}


class RiskCategory(str, Enum):
    """Customer churn risk category values stored in ``prediction_history``."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class UploadFormat(str, Enum):
    """Supported dataset upload file formats."""

    CSV = "CSV"
    XLSX = "XLSX"


class UploadStatus(str, Enum):
    """Batch upload lifecycle statuses tracked in ``upload_history``."""

    UPLOADED = "UPLOADED"
    VALIDATED = "VALIDATED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    COMPLETED = "COMPLETED"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    FAILED = "FAILED"


class AuditAction(str, Enum):
    """User administration actions logged in ``user_audit_logs``."""

    CREATE_USER = "CREATE_USER"
    UPDATE_USER = "UPDATE_USER"
    ROLE_CHANGE = "ROLE_CHANGE"
    PASSWORD_RESET = "PASSWORD_RESET"
    DEACTIVATE_USER = "DEACTIVATE_USER"


PREDICTION_LABEL_MAP: dict[str, str] = {
    "Yes": "Churn",
    "No": "No Churn",
}


def map_prediction_label(predicted_class: str) -> str:
    """Map internal model class ('Yes'/'No') to display label ('Churn'/'No Churn')."""
    try:
        return PREDICTION_LABEL_MAP[predicted_class]
    except KeyError as exc:
        raise ValueError(f"Unsupported internal predicted_class: {predicted_class!r}") from exc


def get_role_display_name(role: UserRole | str) -> str:
    """Return UI display name for a standardized internal role identifier."""
    role_enum = role if isinstance(role, UserRole) else UserRole(role)
    return ROLE_DISPLAY_NAMES[role_enum]


@dataclass(frozen=True)
class UserRecord:
    """Represents a row in the ``users`` table."""

    user_id: int
    full_name: str
    username: str | None
    email: str
    password_hash: str
    role: UserRole
    is_active: bool
    created_at: str
    updated_at: str
    created_by: int | None = None
    updated_by: int | None = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> UserRecord:
        return cls(
            user_id=int(row["user_id"]),
            full_name=str(row["full_name"]),
            username=row["username"],
            email=str(row["email"]),
            password_hash=str(row["password_hash"]),
            role=UserRole(row["role"]),
            is_active=bool(row["is_active"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            created_by=row["created_by"],
            updated_by=row["updated_by"],
        )

    def to_public_dict(self) -> dict[str, Any]:
        """Serialize user fields safely without exposing ``password_hash``."""
        return {
            "user_id": self.user_id,
            "full_name": self.full_name,
            "username": self.username,
            "email": self.email,
            "role": self.role.value,
            "role_display": get_role_display_name(self.role),
            "is_active": self.is_active,
            "account_status": "Active" if self.is_active else "Inactive",
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "created_by": self.created_by,
            "updated_by": self.updated_by,
        }


@dataclass(frozen=True)
class CustomerDataRecord:
    """Represents a row in the ``customer_data`` table."""

    customer_id: int
    customer_reference: str
    gender: str
    senior_citizen: int
    partner: str
    dependents: str
    tenure: int
    phone_service: str
    multiple_lines: str
    internet_service: str
    online_security: str
    online_backup: str
    device_protection: str
    tech_support: str
    streaming_tv: str
    streaming_movies: str
    contract: str
    paperless_billing: str
    payment_method: str
    monthly_charges: float
    total_charges: float
    uploaded_by: int
    created_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> CustomerDataRecord:
        return cls(
            customer_id=int(row["customer_id"]),
            customer_reference=str(row["customer_reference"]),
            gender=str(row["gender"]),
            senior_citizen=int(row["senior_citizen"]),
            partner=str(row["partner"]),
            dependents=str(row["dependents"]),
            tenure=int(row["tenure"]),
            phone_service=str(row["phone_service"]),
            multiple_lines=str(row["multiple_lines"]),
            internet_service=str(row["internet_service"]),
            online_security=str(row["online_security"]),
            online_backup=str(row["online_backup"]),
            device_protection=str(row["device_protection"]),
            tech_support=str(row["tech_support"]),
            streaming_tv=str(row["streaming_tv"]),
            streaming_movies=str(row["streaming_movies"]),
            contract=str(row["contract"]),
            paperless_billing=str(row["paperless_billing"]),
            payment_method=str(row["payment_method"]),
            monthly_charges=float(row["monthly_charges"]),
            total_charges=float(row["total_charges"]),
            uploaded_by=int(row["uploaded_by"]),
            created_at=str(row["created_at"]),
        )


@dataclass(frozen=True)
class UploadHistoryRecord:
    """Represents a row in the ``upload_history`` table."""

    upload_id: int
    user_id: int
    file_name: str
    file_format: UploadFormat
    file_size_bytes: int
    total_records: int
    valid_records: int
    invalid_records: int
    successful_records: int
    failed_records: int
    upload_status: UploadStatus
    uploaded_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> UploadHistoryRecord:
        return cls(
            upload_id=int(row["upload_id"]),
            user_id=int(row["user_id"]),
            file_name=str(row["file_name"]),
            file_format=UploadFormat(row["file_format"]),
            file_size_bytes=int(row["file_size_bytes"]),
            total_records=int(row["total_records"]),
            valid_records=int(row["valid_records"]),
            invalid_records=int(row["invalid_records"]),
            successful_records=int(row["successful_records"]),
            failed_records=int(row["failed_records"]),
            upload_status=UploadStatus(row["upload_status"]),
            uploaded_at=str(row["uploaded_at"]),
        )


@dataclass(frozen=True)
class PredictionHistoryRecord:
    """Represents a row in the ``prediction_history`` table."""

    prediction_id: int
    customer_id: int
    customer_reference: str
    user_id: int
    predicted_class: str
    churn_probability: float
    risk_category: RiskCategory
    explanation: str
    model_version: str
    batch_id: int | None
    prediction_date: str

    @property
    def display_label(self) -> str:
        """Business label mapped from internal ``Yes``/``No`` class."""
        return map_prediction_label(self.predicted_class)

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> PredictionHistoryRecord:
        return cls(
            prediction_id=int(row["prediction_id"]),
            customer_id=int(row["customer_id"]),
            customer_reference=str(row["customer_reference"]),
            user_id=int(row["user_id"]),
            predicted_class=str(row["predicted_class"]),
            churn_probability=float(row["churn_probability"]),
            risk_category=RiskCategory(row["risk_category"]),
            explanation=str(row["explanation"]),
            model_version=str(row["model_version"]),
            batch_id=row["batch_id"],
            prediction_date=str(row["prediction_date"]),
        )


@dataclass(frozen=True)
class ModelMetricsRecord:
    """Represents a row in the ``model_metrics`` table."""

    metric_id: int
    model_name: str
    model_version: str
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    roc_auc: float
    confusion_matrix: str
    evaluation_dataset: str
    evaluation_method: str
    evaluation_date: str
    is_selected: bool

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> ModelMetricsRecord:
        return cls(
            metric_id=int(row["metric_id"]),
            model_name=str(row["model_name"]),
            model_version=str(row["model_version"]),
            accuracy=float(row["accuracy"]),
            precision=float(row["precision"]),
            recall=float(row["recall"]),
            f1_score=float(row["f1_score"]),
            roc_auc=float(row["roc_auc"]),
            confusion_matrix=str(row["confusion_matrix"]),
            evaluation_dataset=str(row["evaluation_dataset"]),
            evaluation_method=str(row["evaluation_method"]),
            evaluation_date=str(row["evaluation_date"]),
            is_selected=bool(row["is_selected"]),
        )


@dataclass(frozen=True)
class UserAuditLogRecord:
    """Represents a row in the ``user_audit_logs`` table."""

    audit_id: int
    actor_user_id: int
    target_user_id: int
    action: AuditAction
    details: str
    action_timestamp: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> UserAuditLogRecord:
        return cls(
            audit_id=int(row["audit_id"]),
            actor_user_id=int(row["actor_user_id"]),
            target_user_id=int(row["target_user_id"]),
            action=AuditAction(row["action"]),
            details=str(row["details"]),
            action_timestamp=str(row["action_timestamp"]),
        )


@dataclass(frozen=True)
class RevokedTokenRecord:
    """Represents a row in the ``revoked_tokens`` table."""

    revocation_id: int
    token_id: str
    user_id: int
    revoked_at: str
    expires_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> RevokedTokenRecord:
        return cls(
            revocation_id=int(row["revocation_id"]),
            token_id=str(row["token_id"]),
            user_id=int(row["user_id"]),
            revoked_at=str(row["revoked_at"]),
            expires_at=str(row["expires_at"]),
        )
