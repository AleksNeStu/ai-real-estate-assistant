"""The mail sender and the frontend URL the mails link to."""

import os
from typing import Optional

from pydantic import BaseModel, Field

from config.port_config import get_frontend_url_for_settings


class EmailFields(BaseModel):
    # Email Settings
    email_provider: str = Field(
        default_factory=lambda: os.getenv("EMAIL_PROVIDER", "console"),
        description="Email provider: console (dev) or smtp (production)",
    )
    email_from_address: str = Field(
        default_factory=lambda: os.getenv("EMAIL_FROM_ADDRESS", "noreply@example.com"),
        description="Default sender email address",
    )
    smtp_host: Optional[str] = Field(
        default_factory=lambda: os.getenv("SMTP_HOST"),
        description="SMTP server hostname",
    )
    smtp_port: int = Field(
        default_factory=lambda: int(os.getenv("SMTP_PORT", "587")),
        description="SMTP server port",
    )
    smtp_username: Optional[str] = Field(
        default_factory=lambda: os.getenv("SMTP_USERNAME"),
        description="SMTP authentication username",
    )
    smtp_password: Optional[str] = Field(
        default_factory=lambda: os.getenv("SMTP_PASSWORD"),
        description="SMTP authentication password",
    )
    smtp_use_tls: bool = Field(
        default_factory=lambda: (
            os.getenv("SMTP_USE_TLS", "true").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Use TLS for SMTP connection",
    )

    # Frontend URL (for email links)
    # Uses port_config for dynamic port allocation support
    frontend_url: str = Field(
        default_factory=lambda: os.getenv("FRONTEND_URL") or get_frontend_url_for_settings(),
        description="Frontend URL for email links (verification, password reset)",
    )
