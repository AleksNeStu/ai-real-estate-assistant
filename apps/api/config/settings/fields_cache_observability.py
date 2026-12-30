"""The response cache, the metrics, the connection pool, the error tracking and the data loading."""

import os
from typing import Optional

from pydantic import BaseModel, Field

from ._helpers import _parse_csv_list


class CacheObservabilityFields(BaseModel):
    # Response Caching (Production Deployment Optimization)
    cache_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("CACHE_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
        )
    )
    cache_ttl_seconds: int = Field(
        default_factory=lambda: int(os.getenv("CACHE_TTL_SECONDS", "300"))
    )
    cache_redis_url: Optional[str] = Field(
        default_factory=lambda: os.getenv("CACHE_REDIS_URL") or os.getenv("REDIS_URL")
    )
    cache_prefix: str = Field(default_factory=lambda: os.getenv("CACHE_PREFIX", "api_cache"))
    cache_max_memory_mb: int = Field(
        default_factory=lambda: int(os.getenv("CACHE_MAX_MEMORY_MB", "100"))
    )
    cache_stale_while_revalidate: bool = Field(
        default_factory=lambda: (
            os.getenv("CACHE_STALE_WHILE_REVALIDATE", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        )
    )

    # Performance Monitoring (Production Deployment Optimization)
    metrics_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("METRICS_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
        )
    )
    metrics_path: str = Field(default_factory=lambda: os.getenv("METRICS_PATH", "/metrics"))
    prometheus_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("PROMETHEUS_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
        )
    )

    # Database Connection Pooling (Production Deployment Optimization)
    db_pool_size: int = Field(default_factory=lambda: int(os.getenv("DB_POOL_SIZE", "10")))
    db_max_overflow: int = Field(default_factory=lambda: int(os.getenv("DB_MAX_OVERFLOW", "20")))
    db_pool_timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("DB_POOL_TIMEOUT_SECONDS", "30"))
    )
    db_pool_recycle_seconds: int = Field(
        default_factory=lambda: int(os.getenv("DB_POOL_RECYCLE_SECONDS", "3600"))
    )
    # Limits on a server database (SQLite has none of them). Without them one
    # query that never ends holds a connection of the pool for ever. A request
    # keeps its session while the assistant writes, so a transaction may be
    # idle for minutes.
    db_statement_timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("DB_STATEMENT_TIMEOUT_SECONDS", "60"))
    )
    db_lock_timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("DB_LOCK_TIMEOUT_SECONDS", "10"))
    )
    db_idle_transaction_timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("DB_IDLE_TRANSACTION_TIMEOUT_SECONDS", "300"))
    )

    # Sentry Error Tracking & APM
    sentry_dsn: Optional[str] = Field(default_factory=lambda: os.getenv("SENTRY_DSN"))
    sentry_traces_sample_rate: float = Field(
        default_factory=lambda: float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.2"))
    )
    sentry_environment: str = Field(
        default_factory=lambda: os.getenv(
            "SENTRY_ENVIRONMENT", os.getenv("ENVIRONMENT", "development")
        )
    )

    # Data Loading
    max_properties: int = 2000
    batch_size: int = 100
    autoload_default_datasets: bool = False
    vector_persist_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("VECTOR_PERSIST_ENABLED", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        )
    )
    crm_webhook_url: Optional[str] = Field(default_factory=lambda: os.getenv("CRM_WEBHOOK_URL"))
    valuation_mode: str = Field(default_factory=lambda: os.getenv("VALUATION_MODE", "simple"))
    # Off: the basic service reads nothing and finds no risk in any contract.
    legal_check_mode: str = Field(default_factory=lambda: os.getenv("LEGAL_CHECK_MODE", "off"))
    data_enrichment_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("DATA_ENRICHMENT_ENABLED", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        )
    )

    # UI Settings
    page_layout: str = "wide"
    initial_sidebar_state: str = "expanded"

    # Dataset URLs
    default_datasets: list[str] = Field(
        default_factory=lambda: _parse_csv_list(os.getenv("DEFAULT_DATASETS"))
    )
