"""Activity, model preference, CMA, audit and feedback models."""

from datetime import UTC, datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.database import Base

from .auth import User

# =============================================================================
# User Activity Analytics Models (Task #82)
# =============================================================================


class UserActivityEvent(Base):
    """User activity events for analytics (Task #82).

    Tracks feature usage, tool invocations, and custom events
    that are not covered by SearchEvent.
    """

    __tablename__ = "user_activity_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # User context (hashed for privacy)
    user_id_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    session_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    # Event details
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    event_category: Mapped[str] = mapped_column(String(50), nullable=False)
    event_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Performance tracking
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Timestamp
    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False, index=True
    )

    __table_args__ = (
        Index("ix_user_activity_session_timestamp", "session_id", "event_timestamp"),
        Index("ix_user_activity_type_timestamp", "event_type", "event_timestamp"),
    )

    def __repr__(self) -> str:
        return f"<UserActivityEvent(id={self.id[:8]}..., type={self.event_type}, session={self.session_id[:8]}...)>"


# =============================================================================
# Model Preferences Per Task (Task #87)
# =============================================================================

# Task type enumeration for model preferences
TASK_TYPES = ("chat", "search", "tools", "analysis", "embedding")


class TaskModelPreference(Base):
    """Model preference per task type (Task #87).

    Allows users to configure different LLM models for different
    task types (chat, search, tools, analysis).
    """

    __tablename__ = "task_model_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # User association
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Task configuration
    task_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)

    # Fallback chain (ordered list of {provider, model_name} dicts)
    fallback_chain: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    __table_args__ = (
        # Unique constraint: one preference per task type per user
        Index("ix_task_model_pref_user_task", "user_id", "task_type", unique=True),
    )

    def __repr__(self) -> str:
        return f"<TaskModelPreference(user={self.user_id[:8]}..., task={self.task_type}, model={self.provider}/{self.model_name})>"


class CMAReportDB(Base):
    """
    Comparative Market Analysis (CMA) report storage.

    Stores generated CMA reports with subject property data,
    selected comparables, adjustments, and final valuation.
    """

    __tablename__ = "cma_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # User association
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Report status
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    # Values: draft, completed, expired

    # Subject property reference
    subject_property_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)

    # Snapshot of subject property at report creation time
    subject_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Comparable properties with scores and adjustments
    # Structure: [{"property_id": str, "similarity_score": float, "adjustments": [...], "adjusted_price": float}]
    comparables: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    # Final valuation result
    # Structure: {"estimated_value": float, "value_range_low": float, "value_range_high": float, "confidence_score": float, "price_per_sqm": float}
    valuation: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Market context at report time (optional)
    # Structure: {"avg_price_per_sqm": float, "median_price": float, "trend": str, "inventory_count": int}
    market_context: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # The secret in the link the owner gives away. Empty until they ask for one,
    # and empty again when they take the link back.
    share_token: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, unique=True, index=True
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    # Relationships
    user: Mapped["User"] = relationship("User", backref="cma_reports")

    __table_args__ = (
        Index("ix_cma_reports_user_status", "user_id", "status"),
        Index("ix_cma_reports_user_created", "user_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<CMAReport(id={self.id[:8]}..., user={self.user_id[:8]}..., status={self.status})>"


# =============================================================================
# Audit Logging System (Task #95)
# =============================================================================


class AuditLogEntry(Base):
    """Tamper-evident audit log with hash chain integrity.

    Records who did what, when, and from where. Append-only entries
    linked via SHA-256 hash chain for tamper detection.
    """

    __tablename__ = "audit_log_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # Who performed the action
    # Not a foreign key: the hash of an entry covers this id, so an account that
    # is deleted must not change it. Without the account it names nobody.
    actor_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    actor_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    actor_role: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # What action was performed
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Where from
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Correlation
    request_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)

    # Tamper-evident hash chain
    prev_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    # Timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )

    __table_args__ = (
        Index("ix_audit_log_action_created", "action", "created_at"),
        Index("ix_audit_log_actor_created", "actor_id", "created_at"),
    )

    def compute_hash(self, previous_hash: str = "") -> str:
        """Compute SHA-256 hash for this entry linked to previous."""
        import hashlib
        import json

        payload = (
            f"{self.actor_id or ''}|{self.action}|{self.resource or ''}|"
            f"{json.dumps(self.details or {}, sort_keys=True, default=str)}|"
            f"{self.id or ''}|{previous_hash}"
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    def __repr__(self) -> str:
        return (
            f"<AuditLogEntry(id={self.id[:8]}..., action={self.action}, "
            f"actor={self.actor_email or 'anonymous'})>"
        )


class SearchFeedback(Base):
    """User relevance rating for search results (Task #118)."""

    __tablename__ = "search_feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    search_query: Mapped[str] = mapped_column(Text, nullable=False)
    property_id: Mapped[str] = mapped_column(String(100), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    __table_args__ = (Index("ix_search_feedback_created", "created_at"),)

    def __repr__(self) -> str:
        return f"<SearchFeedback(id={self.id[:8]}..., rating={self.rating})>"
