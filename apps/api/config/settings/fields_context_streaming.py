"""The context window management and the streaming responses."""

import os

from pydantic import BaseModel, Field


class ContextStreamingFields(BaseModel):
    # =============================================================================
    # Context Window Management
    # =============================================================================
    context_max_utilization_percent: int = Field(
        default_factory=lambda: int(os.getenv("CONTEXT_MAX_UTILIZATION_PERCENT", "75")),
        description="Max context window utilization before optimization (default 75%)",
    )
    context_sliding_window_messages: int = Field(
        default_factory=lambda: int(os.getenv("CONTEXT_SLIDING_WINDOW_MESSAGES", "50")),
        description="Number of recent messages to keep in sliding window",
    )
    context_summarization_threshold_percent: int = Field(
        default_factory=lambda: int(os.getenv("CONTEXT_SUMMARIZATION_THRESHOLD_PERCENT", "80")),
        description="Trigger summarization when context exceeds this percentage",
    )
    context_compression_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("CONTEXT_COMPRESSION_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable compression of repeated content in context",
    )
    context_metrics_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("CONTEXT_METRICS_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable context usage metrics logging",
    )
    context_priority_system_weight: float = Field(
        default_factory=lambda: float(os.getenv("CONTEXT_PRIORITY_SYSTEM_WEIGHT", "1.0")),
        description="Weight for system messages in priority selection (0.0-1.0)",
    )
    context_priority_recent_weight: float = Field(
        default_factory=lambda: float(os.getenv("CONTEXT_PRIORITY_RECENT_WEIGHT", "0.8")),
        description="Weight decay factor for older messages in priority selection",
    )

    # What a person asked the assistant is deleted this many days after the last
    # message of the conversation, with an account or without one. 0 keeps every
    # conversation until its account is deleted, and those of visitors without an
    # account forever: the privacy page then promises an end that never comes.
    chat_retention_days: int = Field(
        default_factory=lambda: int(os.getenv("CHAT_RETENTION_DAYS", "30")),
        ge=0,
        description="Days a conversation with the assistant is kept (0 = no end)",
    )

    # =============================================================================
    # Streaming Settings (Response Streaming Improvements)
    # =============================================================================
    stream_heartbeat_interval_seconds: int = Field(
        default_factory=lambda: int(os.getenv("STREAM_HEARTBEAT_INTERVAL_SECONDS", "15")),
        description="Interval in seconds between SSE heartbeat comments",
    )
    stream_timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("STREAM_TIMEOUT_SECONDS", "300")),
        description="Maximum duration in seconds for streaming responses",
    )
    stream_backoff_initial_ms: int = Field(
        default_factory=lambda: int(os.getenv("STREAM_BACKOFF_INITIAL_MS", "1000")),
        description="Initial backoff delay in milliseconds for reconnection",
    )
    stream_backoff_max_ms: int = Field(
        default_factory=lambda: int(os.getenv("STREAM_BACKOFF_MAX_MS", "30000")),
        description="Maximum backoff delay in milliseconds for reconnection",
    )
    stream_backoff_multiplier: float = Field(
        default_factory=lambda: float(os.getenv("STREAM_BACKOFF_MULTIPLIER", "2.0")),
        description="Exponential backoff multiplier for reconnection",
    )
    stream_max_retries: int = Field(
        default_factory=lambda: int(os.getenv("STREAM_MAX_RETRIES", "10")),
        description="Maximum reconnection attempts before giving up",
    )
    stream_metrics_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("STREAM_METRICS_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable streaming metrics collection",
    )
    stream_degradation_threshold: int = Field(
        default_factory=lambda: int(os.getenv("STREAM_DEGRADATION_THRESHOLD", "3")),
        description="Consecutive failures before degrading to non-streaming mode",
    )
