"""Health, notification, model-catalogue and prompt-template models."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator


class HealthCheck(BaseModel):
    """Health check response model."""

    status: str
    version: str


class AdminVersionInfo(BaseModel):
    version: str
    environment: str
    app_title: str
    python_version: str
    platform: str


class NotificationsAdminStats(BaseModel):
    scheduler_running: bool
    alerts_storage_path: str

    sent_alerts_total: int
    pending_alerts_total: int
    pending_alerts_by_type: Dict[str, int] = Field(default_factory=dict)
    pending_alerts_oldest_created_at: Optional[datetime] = None
    pending_alerts_newest_created_at: Optional[datetime] = None


class NotificationSettings(BaseModel):
    """User notification settings (Task #86)."""

    # Notification type toggles
    price_alerts_enabled: bool = True
    new_listings_enabled: bool = True
    saved_search_enabled: bool = True
    market_updates_enabled: bool = False

    # Frequency settings
    alert_frequency: str = "daily"  # instant, daily, weekly

    # Channel selection
    email_enabled: bool = True
    push_enabled: bool = False
    in_app_enabled: bool = True

    # Advanced settings
    quiet_hours_start: Optional[str] = None  # HH:MM format
    quiet_hours_end: Optional[str] = None  # HH:MM format
    price_drop_threshold: float = 5.0  # percentage

    # Digest settings
    daily_digest_time: str = "09:00"
    weekly_digest_day: str = "monday"

    # Expert/Marketing preferences
    expert_mode: bool = False
    marketing_emails: bool = False

    # Unsubscribe info (read-only)
    unsubscribe_token: Optional[str] = None
    unsubscribed_at: Optional[datetime] = None
    unsubscribed_types: Optional[List[str]] = None


class NotificationSettingsUpdate(BaseModel):
    """Update payload for notification settings (partial updates allowed)."""

    # Notification type toggles
    price_alerts_enabled: Optional[bool] = None
    new_listings_enabled: Optional[bool] = None
    saved_search_enabled: Optional[bool] = None
    market_updates_enabled: Optional[bool] = None

    # Frequency settings
    alert_frequency: Optional[str] = None

    # Channel selection
    email_enabled: Optional[bool] = None
    push_enabled: Optional[bool] = None
    in_app_enabled: Optional[bool] = None

    # Advanced settings
    quiet_hours_start: Optional[str] = None
    quiet_hours_end: Optional[str] = None
    price_drop_threshold: Optional[float] = None

    # Digest settings
    daily_digest_time: Optional[str] = None
    weekly_digest_day: Optional[str] = None

    # Expert/Marketing preferences
    expert_mode: Optional[bool] = None
    marketing_emails: Optional[bool] = None


class NotificationPreviewRequest(BaseModel):
    """Request to send a test notification."""

    channel: str = "email"  # email, push, in_app
    notification_type: str = "price_alert"  # price_alert, new_listing, etc.


class NotificationPreviewResponse(BaseModel):
    """Response after sending a test notification."""

    success: bool
    message: str
    channel: str
    notification_type: str


class ModelPricing(BaseModel):
    input_price_per_1m: float
    output_price_per_1m: float
    currency: str = "USD"


class ModelCatalogItem(BaseModel):
    id: str
    display_name: str
    provider_name: str
    context_window: int
    pricing: Optional[ModelPricing] = None
    capabilities: List[str] = Field(default_factory=list)
    description: Optional[str] = None
    recommended_for: List[str] = Field(default_factory=list)


class ModelProviderCatalog(BaseModel):
    name: str
    display_name: str
    is_local: bool
    requires_api_key: bool
    models: List[ModelCatalogItem]
    runtime_available: Optional[bool] = None
    available_models: Optional[List[str]] = None
    runtime_error: Optional[str] = None


class ModelRuntimeTestResponse(BaseModel):
    provider: str
    is_local: bool
    runtime_available: Optional[bool] = None
    available_models: Optional[List[str]] = None
    runtime_error: Optional[str] = None


class LiveProviderModelsResponse(BaseModel):
    """What one provider serves right now, against its catalogue."""

    provider: str
    display_name: str
    reachable: bool
    models: List[str] = Field(default_factory=list)
    source: str = "none"
    error: Optional[str] = None
    checked_at: datetime
    gone: List[str] = Field(default_factory=list)
    new: List[str] = Field(default_factory=list)


class ModelPreferences(BaseModel):
    preferred_provider: Optional[str] = None
    preferred_model: Optional[str] = None


class ModelPreferencesUpdate(BaseModel):
    preferred_provider: Optional[str] = None
    preferred_model: Optional[str] = None

    @model_validator(mode="after")
    def validate_not_empty(self) -> "ModelPreferencesUpdate":
        if self.preferred_provider is None and self.preferred_model is None:
            raise ValueError(
                "At least one of preferred_provider or preferred_model must be provided"
            )
        return self


class PromptTemplateVariableInfo(BaseModel):
    name: str
    description: str
    required: bool = True
    example: Optional[str] = None


class PromptTemplateInfo(BaseModel):
    id: str
    title: str
    category: str
    description: str
    template_text: str
    variables: List[PromptTemplateVariableInfo]


class PromptTemplateApplyRequest(BaseModel):
    template_id: str
    variables: Dict[str, Any] = Field(default_factory=dict)


class PromptTemplateApplyResponse(BaseModel):
    template_id: str
    rendered_text: str
