"""API access control, CORS, the email-code and JWT authentication, and the database."""

import os
from typing import Optional

from pydantic import BaseModel, Field

from config.state import state_path

from ._helpers import _parse_csv_list


class AccessAuthFields(BaseModel):
    # API Access Control
    api_access_key: Optional[str] = Field(default_factory=lambda: os.getenv("API_ACCESS_KEY"))
    api_access_keys: list[str] = Field(
        default_factory=lambda: _parse_csv_list(os.getenv("API_ACCESS_KEYS"))
    )
    api_access_key_secondary: Optional[str] = Field(
        default_factory=lambda: os.getenv("API_ACCESS_KEY_SECONDARY")
    )
    api_rate_limit_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("API_RATE_LIMIT_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        )
    )
    api_rate_limit_rpm: int = Field(
        default_factory=lambda: int(os.getenv("API_RATE_LIMIT_RPM", "600"))
    )

    # An optional challenge against bots (Cloudflare Turnstile) on the routes
    # that mail a typed address. Both keys or nothing: without them the routes
    # work as before.
    turnstile_site_key: str = Field(
        default_factory=lambda: os.getenv("TURNSTILE_SITE_KEY", "").strip()
    )
    turnstile_secret_key: str = Field(
        default_factory=lambda: os.getenv("TURNSTILE_SECRET_KEY", "").strip()
    )

    # Filter preset limits
    max_filter_presets_per_user: int = Field(
        default=20,
        description="Maximum number of filter presets per user",
    )

    cors_allow_origins: list[str] = Field(
        default_factory=lambda: (
            [o.strip() for o in os.getenv("CORS_ALLOW_ORIGINS", "").split(",") if o.strip()]
            if os.getenv("ENVIRONMENT", "development").strip().lower() == "production"
            else [
                o.strip()
                for o in os.getenv(
                    "CORS_ALLOW_ORIGINS",
                    "http://localhost:3000,http://localhost:3803",
                ).split(",")
                if o.strip()
            ]
        )
    )

    # Auth (Legacy - Email Code Auth)
    auth_email_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_EMAIL_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        )
    )
    auth_code_ttl_minutes: int = Field(
        default_factory=lambda: int(os.getenv("AUTH_CODE_TTL_MINUTES", "10"))
    )
    session_ttl_days: int = Field(default_factory=lambda: int(os.getenv("SESSION_TTL_DAYS", "30")))
    auth_storage_dir: str = Field(
        default_factory=lambda: str(state_path(".auth", env="AUTH_STORAGE_DIR"))
    )

    # JWT Authentication
    jwt_secret_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("JWT_SECRET_KEY"),
        description="Secret key for JWT token signing (required in production)",
    )
    jwt_algorithm: str = Field(
        default_factory=lambda: os.getenv("JWT_ALGORITHM", "HS256"),
        description="JWT signing algorithm",
    )
    jwt_access_token_expire_minutes: int = Field(
        default_factory=lambda: int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "15")),
        description="Access token expiration time in minutes",
    )
    jwt_refresh_token_expire_days: int = Field(
        default_factory=lambda: int(os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "7")),
        description="Refresh token expiration time in days",
    )

    # Account Lockout (Auth Security Hardening)
    auth_lockout_max_attempts: int = Field(
        default_factory=lambda: int(os.getenv("AUTH_LOCKOUT_MAX_ATTEMPTS", "5")),
        description="Maximum failed login attempts before account lockout",
    )
    auth_lockout_duration_minutes: int = Field(
        default_factory=lambda: int(os.getenv("AUTH_LOCKOUT_DURATION_MINUTES", "15")),
        description="Account lockout duration in minutes",
    )

    # Database
    database_url: Optional[str] = Field(
        default_factory=lambda: os.getenv("DATABASE_URL"),
        description="Database connection URL (defaults to SQLite if not set)",
    )
