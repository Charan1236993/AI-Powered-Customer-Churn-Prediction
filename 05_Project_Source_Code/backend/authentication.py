"""Argon2 password hashing, JWT HS256 token management, and revocation helpers.

Aligned with FRD V1.2 (FR-001, FR-014) and TDD V1.4 (Sections 7.1-7.3, 13.1, 13.4).
"""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from database.db_connection import transaction, utc_now_iso
from database.models import UserRecord

JWT_ALGORITHM = "HS256"
MIN_JWT_SECRET_LENGTH = 32
DEFAULT_JWT_EXPIRE_MINUTES = 30
DEFAULT_PASSWORD_MIN_LENGTH = 12
REQUIRED_TOKEN_CLAIMS = ["sub", "jti", "exp", "iat"]

_password_hasher = PasswordHasher()


class AuthenticationError(Exception):
    """Base error raised for authentication or token verification failures."""


class InvalidCredentialsError(AuthenticationError):
    """Raised when login credentials do not match any user account."""


class InactiveAccountError(AuthenticationError):
    """Raised when a deactivated user attempts to authenticate."""


class InvalidTokenError(AuthenticationError):
    """Raised when a JWT is malformed, improperly signed, or missing required claims."""


class ExpiredTokenError(AuthenticationError):
    """Raised when a JWT has passed its expiration timestamp."""


class RevokedTokenError(AuthenticationError):
    """Raised when a JWT's ``jti`` appears in ``revoked_tokens``."""


class TokenRevocationError(AuthenticationError):
    """Raised when backend token revocation cannot be confirmed."""


def get_jwt_secret_key() -> str:
    """Load the JWT signing secret from environment variables.

    Never falls back to a hardcoded default secret.
    """
    secret = os.getenv("JWT_SECRET_KEY", "")
    if not secret or len(secret) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            "JWT_SECRET_KEY environment variable must be set and at least "
            f"{MIN_JWT_SECRET_LENGTH} characters long."
        )
    return secret


def get_jwt_expire_minutes() -> int:
    """Return configured access-token lifetime in minutes (positive integer)."""
    raw_value = os.getenv("JWT_EXPIRE_MINUTES", str(DEFAULT_JWT_EXPIRE_MINUTES))
    try:
        minutes = int(raw_value)
    except ValueError as exc:
        raise RuntimeError("JWT_EXPIRE_MINUTES must be a positive integer.") from exc
    if minutes <= 0:
        raise RuntimeError("JWT_EXPIRE_MINUTES must be a positive integer.")
    return minutes


def get_jwt_issuer() -> str | None:
    """Return optional configured JWT issuer claim."""
    value = os.getenv("JWT_ISSUER")
    return value.strip() if value and value.strip() else None


def get_jwt_audience() -> str | None:
    """Return optional configured JWT audience claim."""
    value = os.getenv("JWT_AUDIENCE")
    return value.strip() if value and value.strip() else None


def get_password_min_length() -> int:
    """Return configurable minimum password length (default: 12)."""
    raw_value = os.getenv("PASSWORD_MIN_LENGTH", str(DEFAULT_PASSWORD_MIN_LENGTH))
    try:
        min_length = int(raw_value)
    except ValueError as exc:
        raise RuntimeError("PASSWORD_MIN_LENGTH must be a positive integer.") from exc
    if min_length < 8:
        raise RuntimeError("PASSWORD_MIN_LENGTH must be at least 8.")
    return min_length


def validate_password_policy(plain_password: str) -> None:
    """Validate password strength against configurable baseline security rules.

    Because FRD Section 7 does not mandate exact numeric thresholds, this uses
    a safe configurable default (minimum 12 characters with uppercase, lowercase,
    digit, and special character).
    """
    if not isinstance(plain_password, str) or not plain_password:
        raise ValueError("Password is required.")

    min_length = get_password_min_length()
    if len(plain_password) < min_length:
        raise ValueError(f"Password must be at least {min_length} characters long.")
    if not any(ch.isupper() for ch in plain_password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not any(ch.islower() for ch in plain_password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not any(ch.isdigit() for ch in plain_password):
        raise ValueError("Password must include at least one digit.")
    if not any(not ch.isalnum() for ch in plain_password):
        raise ValueError("Password must include at least one special character.")


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using Argon2."""
    if not plain_password:
        raise ValueError("Password must not be empty.")
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain-text password against an Argon2 hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def create_access_token(
    user_id: int,
    *,
    expires_minutes: int | None = None,
) -> dict[str, Any]:
    """Generate a signed JWT HS256 access token containing required claims.

    Authorization decisions always read the current role and active status from
    SQLite rather than trusting claims stored inside the token.
    """
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("user_id must be a positive integer.")

    ttl_minutes = get_jwt_expire_minutes() if expires_minutes is None else expires_minutes
    if ttl_minutes <= 0:
        raise ValueError("expires_minutes must be a positive integer.")

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ttl_minutes)
    jti = uuid.uuid4().hex

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }

    issuer = get_jwt_issuer()
    if issuer is not None:
        payload["iss"] = issuer

    audience = get_jwt_audience()
    if audience is not None:
        payload["aud"] = audience

    token = jwt.encode(payload, get_jwt_secret_key(), algorithm=JWT_ALGORITHM)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": ttl_minutes * 60,
        "expires_at": expires_at.isoformat(),
        "jti": jti,
    }


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify a JWT HS256 access token signature, algorithm, expiry, and claims.

    Raises:
        ExpiredTokenError: If the token has expired.
        InvalidTokenError: If signature, algorithm, structure, or claims are invalid.
    """
    if not token or not isinstance(token, str):
        raise InvalidTokenError("Authentication token is required.")

    try:
        unverified_header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Invalid authentication token.") from exc

    if unverified_header.get("alg") != JWT_ALGORITHM:
        raise InvalidTokenError("Invalid authentication token algorithm.")

    secret = get_jwt_secret_key()
    issuer = get_jwt_issuer()
    audience = get_jwt_audience()

    decode_kwargs: dict[str, Any] = {
        "algorithms": [JWT_ALGORITHM],
        "options": {
            "require": REQUIRED_TOKEN_CLAIMS,
            "verify_signature": True,
            "verify_exp": True,
            "verify_iat": True,
            "verify_iss": issuer is not None,
            "verify_aud": audience is not None,
        },
    }
    if issuer is not None:
        decode_kwargs["issuer"] = issuer
    if audience is not None:
        decode_kwargs["audience"] = audience

    try:
        claims = jwt.decode(token, secret, **decode_kwargs)
    except jwt.ExpiredSignatureError as exc:
        raise ExpiredTokenError("Authentication token has expired.") from exc
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Invalid authentication token.") from exc

    sub = claims.get("sub")
    jti = claims.get("jti")
    exp = claims.get("exp")

    if not isinstance(sub, str) or not sub.isdigit() or int(sub) <= 0:
        raise InvalidTokenError("Authentication token is missing a valid subject claim.")
    if not isinstance(jti, str) or not jti.strip():
        raise InvalidTokenError("Authentication token is missing a valid token identifier.")
    if not isinstance(exp, (int, float)):
        raise InvalidTokenError("Authentication token is missing a valid expiry claim.")

    return {
        "user_id": int(sub),
        "jti": jti.strip(),
        "exp": int(exp),
        "iat": int(claims["iat"]),
        "expires_at": datetime.fromtimestamp(int(exp), tz=timezone.utc).isoformat(),
    }


def is_token_revoked(conn: sqlite3.Connection, token_id: str) -> bool:
    """Check whether a token identifier (``jti``) is recorded in ``revoked_tokens``."""
    row = conn.execute(
        "SELECT 1 FROM revoked_tokens WHERE token_id = ? LIMIT 1",
        (token_id,),
    ).fetchone()
    return row is not None


def revoke_token(
    conn: sqlite3.Connection,
    token_id: str,
    user_id: int,
    expires_at: str,
) -> None:
    """Persist a revoked JWT identifier (``jti``) inside an explicit transaction.

    Raw JWT strings are never stored in the database.
    """
    if not token_id or not token_id.strip():
        raise TokenRevocationError("Cannot revoke token without a valid token identifier.")

    revoked_at = utc_now_iso()
    try:
        with transaction(conn, immediate=True):
            conn.execute(
                """
                INSERT INTO revoked_tokens (token_id, user_id, revoked_at, expires_at)
                VALUES (?, ?, ?, ?)
                """,
                (token_id.strip(), user_id, revoked_at, expires_at),
            )
    except sqlite3.IntegrityError as exc:
        # Treat duplicate jti revocation for the same user as already revoked;
        # reject unexpected integrity failures (e.g., invalid user_id FK).
        if is_token_revoked(conn, token_id.strip()):
            return
        raise TokenRevocationError("Token revocation failed.") from exc
    except sqlite3.Error as exc:
        raise TokenRevocationError("Token revocation failed.") from exc


def cleanup_expired_revoked_tokens(
    conn: sqlite3.Connection,
    *,
    now_iso: str | None = None,
) -> int:
    """Delete ``revoked_tokens`` rows whose original token expiry has passed."""
    cutoff = utc_now_iso() if now_iso is None else now_iso
    with transaction(conn):
        cursor = conn.execute(
            "DELETE FROM revoked_tokens WHERE expires_at < ?",
            (cutoff,),
        )
        return int(cursor.rowcount)


def authenticate_user(
    conn: sqlite3.Connection,
    identifier: str,
    password: str,
) -> UserRecord:
    """Authenticate an active user by email or username and Argon2 password."""
    cleaned = (identifier or "").strip()
    if not cleaned or not password:
        raise InvalidCredentialsError("Invalid credentials.")

    row = conn.execute(
        """
        SELECT *
        FROM users
        WHERE LOWER(email) = LOWER(?)
           OR (username IS NOT NULL AND LOWER(username) = LOWER(?))
        LIMIT 1
        """,
        (cleaned, cleaned),
    ).fetchone()

    if row is None:
        raise InvalidCredentialsError("Invalid credentials.")

    user = UserRecord.from_row(row)
    if not verify_password(password, user.password_hash):
        raise InvalidCredentialsError("Invalid credentials.")

    if not user.is_active:
        raise InactiveAccountError("Account is deactivated.")

    return user
