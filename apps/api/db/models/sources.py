"""Data source, sync history and bulk job models."""

from datetime import UTC, datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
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
# Data Source Management Models (Task #79)
# =============================================================================


class DataSourceDB(Base):
    """Database model for tracking configured data sources.

    Stores configuration and status for all property data ingestion sources:
    - File uploads (CSV, Excel, JSON)
    - URL-based imports
    - Portal API connections
    """

    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # Source identification
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Source type: 'file_upload', 'url', 'portal_api', 'json'
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    # Source configuration (JSON)
    # For file_upload: {"filename": "...", "file_path": "...", "size_bytes": ..., "sheet_name": "..."}
    # For url: {"url": "...", "sheet_name": "...", "header_row": 0}
    # For portal_api: {"portal": "otodom", "city": "Warsaw", "filters": {...}}
    config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Status tracking
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )  # pending, active, syncing, error, disabled

    # Sync tracking
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True
    )  # success, failed, partial
    last_sync_duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Statistics
    total_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_records_synced: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Health indicators
    health_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)  # 0-100
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Scheduling (for future cron integration)
    sync_schedule: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )  # cron expression
    auto_sync_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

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

    # Relationships
    sync_history: Mapped[list["DataSourceSyncHistory"]] = relationship(
        "DataSourceSyncHistory", back_populates="data_source", cascade="all, delete-orphan"
    )

    # Indexes (status and source_type have inline index=True)
    __table_args__ = (Index("ix_data_sources_created", "created_at"),)

    def __repr__(self) -> str:
        return f"<DataSourceDB(id={self.id[:8]}..., name={self.name[:30]}, type={self.source_type}, status={self.status})>"


class DataSourceSyncHistory(Base):
    """Track sync history for each data source.

    Records each sync operation with timing, results, and error details.
    Used for health score calculation and debugging.
    """

    __tablename__ = "data_source_sync_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    data_source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Sync details
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # running, success, failed, partial

    # Results
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_added: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Error tracking
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Relationships
    data_source: Mapped["DataSourceDB"] = relationship(
        "DataSourceDB", back_populates="sync_history"
    )

    # Indexes
    __table_args__ = (Index("ix_sync_history_source_started", "data_source_id", "started_at"),)

    def __repr__(self) -> str:
        return f"<DataSourceSyncHistory(id={self.id[:8]}..., source_id={self.data_source_id[:8]}..., status={self.status})>"


# =============================================================================
# Bulk Import/Export Job Models (Task #80)
# =============================================================================


class BulkJob(Base):
    """Database model for tracking async bulk import/export jobs.

    Stores job status, progress, and results for long-running operations
    that are executed in the background using FastAPI BackgroundTasks.
    """

    __tablename__ = "bulk_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # Job identification
    job_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # import, export
    source_type: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )  # url, file_upload, portal_api, search

    # User who initiated the job
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Job configuration
    config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Status tracking
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )  # pending, running, completed, failed, cancelled

    # Progress tracking
    records_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    progress_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Results
    result_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)  # Download URL
    result_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Summary stats

    # Error tracking
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )  # For result cleanup

    # Relationships
    user: Mapped[Optional["User"]] = relationship("User", backref="bulk_jobs")

    # Indexes
    __table_args__ = (
        Index("ix_bulk_jobs_type_status", "job_type", "status"),
        Index("ix_bulk_jobs_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<BulkJob(id={self.id[:8]}..., type={self.job_type}, status={self.status}, progress={self.progress_percent}%)>"
