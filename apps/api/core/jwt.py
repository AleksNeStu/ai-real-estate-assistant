"""JWT token creation and validation."""

import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any, Optional

import jwt

from config.settings import get_settings

# Cache the generated dev secret so tokens stay valid within a process
_dev_jwt_secret: str | None = None


def get_jwt_secret() -> str:
    """Get JWT secret key from settings."""
    global _dev_jwt_secret

    settings = get_settings()
    secret = settings.jwt_secret_key
    if not secret:
        if settings.environment.lower() == "production":
            raise ValueError("JWT_SECRET_KEY must be set in production")
        # Use a cached random secret for development so tokens remain
        # valid within the same process (e.g., during test runs).
        if _dev_jwt_secret is None:
            _dev_jwt_secret = secrets.token_hex(32)
            import logging

            logging.getLogger(__name__).warning(
                "JWT_SECRET_KEY not set — using generated secret. "
                "Tokens will not persist across restarts."
            )
        secret = _dev_jwt_secret
    return secret


def get_jwt_algorithm() -> str:
    """Get JWT algorithm from settings."""
    settings = get_settings()
    return settings.jwt_algorithm or "HS256"


def get_access_token_expire_minutes() -> int:
    """Get access token expiration time in minutes."""
    settings = get_settings()
    return settings.jwt_access_token_expire_minutes or 15


def get_refresh_token_expire_days() -> int:
    """Get refresh token expiration time in days."""
    settings = get_settings()
    return settings.jwt_refresh_token_expire_days or 7


def create_access_token(
    subject: str,
    roles: Optional[list[str]] = None,
    additional_claims: Optional[dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Create a JWT access token.

    Args:
        subject: Token subject (usually user ID)
        roles: List of user roles
        additional_claims: Additional claims to include in the token
        expires_delta: Custom expiration time delta

    Returns:
        Encoded JWT token string
    """
    settings = get_settings()

    if expires_delta is None:
        expires_delta = timedelta(minutes=get_access_token_expire_minutes())

    now = datetime.now(UTC)
    expire = now + expires_delta

    to_encode: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "iat": now,
        "type": "access",
    }

    if roles:
        to_encode["roles"] = roles

    if additional_claims:
        to_encode.update(additional_claims)

    # Add issuer if configured
    if hasattr(settings, "app_title"):
        to_encode["iss"] = settings.app_title

    encoded_jwt = jwt.encode(
        to_encode,
        get_jwt_secret(),
        algorithm=get_jwt_algorithm(),
    )
    return encoded_jwt


def verify_access_token(token: str) -> dict[str, Any]:
    """
    Verify and decode a JWT access token.

    Args:
        token: Encoded JWT token string

    Returns:
        Decoded token payload

    Raises:
        jwt.ExpiredSignatureError: If token has expired
        jwt.InvalidTokenError: If token is invalid
    """
    payload = jwt.decode(
        token,
        get_jwt_secret(),
        algorithms=[get_jwt_algorithm()],
        options={
            "verify_exp": True,
            "verify_iat": True,
            "require": ["exp", "iat", "sub"],
        },
    )

    # Verify token type
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")

    return payload


def generate_refresh_token() -> str:
    """
    Generate a secure refresh token.

    Returns:
        URL-safe refresh token string
    """
    return secrets.token_urlsafe(32)


def generate_verification_token() -> str:
    """
    Generate a secure email verification token.

    Returns:
        URL-safe verification token string
    """
    return secrets.token_urlsafe(32)


def generate_password_reset_token() -> str:
    """
    Generate a secure password reset token.

    Returns:
        URL-safe reset token string
    """
    return secrets.token_urlsafe(32)


def generate_csrf_token() -> str:
    """
    Generate a CSRF token.

    Returns:
        URL-safe CSRF token string
    """
    return secrets.token_urlsafe(32)


_CSRF_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


def own_csrf_token(token: str | None) -> str | None:
    """The token when it can be one of ours. What a cookie says is not repeated otherwise."""
    return token if token and _CSRF_TOKEN.fullmatch(token) else None


def create_csrf_token_hash(csrf_token: str) -> str:
    """
    Create a hash of the CSRF token for cookie storage.

    Args:
        csrf_token: CSRF token to hash

    Returns:
        SHA256 hash of the token
    """
    import hashlib

    return hashlib.sha256(csrf_token.encode()).hexdigest()
