"""The integrations: e-signature, the MCP connectors and the property enrichment."""

import os
from typing import Optional

from pydantic import BaseModel, Field

from ._helpers import _parse_csv_list


class IntegrationFields(BaseModel):
    # =============================================================================
    # E-Signature Integration (Task #57)
    # =============================================================================
    hellosign_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("HELLOSIGN_API_KEY"),
        description="HelloSign (Dropbox Sign) API key",
    )
    hellosign_client_id: Optional[str] = Field(
        default_factory=lambda: os.getenv("HELLOSIGN_CLIENT_ID"),
        description="HelloSign OAuth client ID (for embedded signing)",
    )
    hellosign_webhook_secret: Optional[str] = Field(
        default_factory=lambda: os.getenv("HELLOSIGN_WEBHOOK_SECRET"),
        description="Secret for verifying HelloSign webhook signatures",
    )
    esignature_provider: str = Field(
        default_factory=lambda: os.getenv("ESIGNATURE_PROVIDER", "hellosign"),
        description="E-signature provider (hellosign, docusign)",
    )
    esignature_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("ESIGNATURE_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable e-signature functionality",
    )
    esignature_default_expiry_days: int = Field(
        default_factory=lambda: int(os.getenv("ESIGNATURE_DEFAULT_EXPIRY_DAYS", "30")),
        description="Default days until signature request expires",
    )
    esignature_reminder_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("ESIGNATURE_REMINDER_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable automatic reminders for pending signatures",
    )

    # =============================================================================
    # MCP Connector Settings (Task #64)
    # =============================================================================
    mcp_edition: str = Field(
        default_factory=lambda: os.getenv("MCP_EDITION", "community"),
        description="MCP edition: community, pro, or enterprise",
    )
    mcp_allowlist: list[str] = Field(
        default_factory=lambda: _parse_csv_list(os.getenv("MCP_ALLOWLIST")),
        description="Comma-separated list of allowlisted connectors for CE",
    )
    mcp_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("MCP_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable MCP connector functionality",
    )
    mcp_default_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("MCP_DEFAULT_TIMEOUT_SECONDS", "30")),
        description="Default timeout for MCP operations",
    )
    mcp_pool_max_connections: int = Field(
        default_factory=lambda: int(os.getenv("MCP_POOL_MAX_CONNECTIONS", "10")),
        description="Maximum connections per connector pool",
    )
    mcp_data_minimization_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("MCP_DATA_MINIMIZATION_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable PII stripping for MCP requests",
    )

    # =============================================================================
    # =============================================================================
    # Property Enrichment Settings (Task #78)
    # =============================================================================
    enrichment_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("ENRICHMENT_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable property data enrichment from external sources",
    )
    enrichment_default_ttl: int = Field(
        default_factory=lambda: int(os.getenv("ENRICHMENT_DEFAULT_TTL", "3600")),
        description="Default TTL for enrichment cache in seconds",
    )
    enrichment_parallel_execution: bool = Field(
        default_factory=lambda: (
            os.getenv("ENRICHMENT_PARALLEL_EXECUTION", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Run enrichers in parallel",
    )
    enrichment_max_concurrent: int = Field(
        default_factory=lambda: int(os.getenv("ENRICHMENT_MAX_CONCURRENT", "5")),
        description="Maximum concurrent enrichers",
    )
    enrichment_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("ENRICHMENT_TIMEOUT_SECONDS", "30")),
        description="Default timeout for enrichment operations",
    )
    enrichment_sources: list[str] = Field(
        default_factory=lambda: _parse_csv_list(os.getenv("ENRICHMENT_SOURCES")),
        description="Comma-separated list of enabled enrichment sources (empty = all)",
    )
    enrichment_cache_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("ENRICHMENT_CACHE_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable caching for enrichment results",
    )
    enrichment_fallback_on_error: bool = Field(
        default_factory=lambda: (
            os.getenv("ENRICHMENT_FALLBACK_ON_ERROR", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Use fallback values when enrichment fails",
    )
