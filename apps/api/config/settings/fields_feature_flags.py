"""The feature flags and the privileged accounts the deployment reads."""

import os
from typing import Optional

from pydantic import BaseModel, Field


class FeatureFlagFields(BaseModel):
    # Feature Flags
    auth_jwt_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_JWT_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable JWT-based authentication",
    )
    auth_registration_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_REGISTRATION_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Allow new user registration",
    )
    auth_email_verification_required: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_EMAIL_VERIFICATION_REQUIRED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Require email verification before account activation",
    )
    auth_oauth_google_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_OAUTH_GOOGLE_ENABLED", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable Google OAuth login",
    )
    auth_oauth_apple_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_OAUTH_APPLE_ENABLED", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable Apple Sign-In",
    )
    auth_oauth_github_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_OAUTH_GITHUB_ENABLED", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable GitHub sign-in",
    )
    auth_oauth_microsoft_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_OAUTH_MICROSOFT_ENABLED", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable Microsoft sign-in",
    )
    auth_oauth_linkedin_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_OAUTH_LINKEDIN_ENABLED", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable LinkedIn sign-in",
    )
    auth_magic_link_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("AUTH_MAGIC_LINK_ENABLED", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable passwordless sign-in by an e-mailed link",
    )
    admin_emails: list[str] = Field(
        default_factory=lambda: [
            part.strip().lower()
            for part in os.getenv("ADMIN_EMAILS", "").split(",")
            if part.strip()
        ],
        description="Accounts that may reach the admin API (comma-separated e-mails)",
    )
    admin_service_token: Optional[str] = Field(
        default_factory=lambda: os.getenv("ADMIN_SERVICE_TOKEN"),
        description="A machine credential for the admin API: the deployment's own "
        "scripts present it in the X-Admin-Token header",
    )
