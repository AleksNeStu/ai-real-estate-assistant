"""
Notification system for email alerts and updates.

Provides email notifications for:
- Price drops
- New property matches
- Saved search alerts
- Market updates
- Daily/weekly digests
"""

from .alert_manager import Alert, AlertManager, AlertType
from .email_service import (
    EmailConfig,
    EmailProvider,
    EmailSendError,
    EmailService,
    EmailServiceFactory,
    EmailValidationError,
)
from .email_templates import (
    DigestTemplate,
    EmailTemplate,
    MarketUpdateTemplate,
    NewPropertyTemplate,
    PriceDropTemplate,
    TestEmailTemplate,
)

__all__ = [
    # Email Service
    "EmailService",
    "EmailConfig",
    "EmailProvider",
    "EmailServiceFactory",
    "EmailValidationError",
    "EmailSendError",
    # Alert Manager
    "AlertManager",
    "AlertType",
    "Alert",
    # Email Templates
    "EmailTemplate",
    "PriceDropTemplate",
    "NewPropertyTemplate",
    "DigestTemplate",
    "TestEmailTemplate",
    "MarketUpdateTemplate",
]
