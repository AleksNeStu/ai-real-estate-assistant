"""Saved search, collection, favorite and filter preset models."""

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


class SavedSearchDB(Base):
    """Database model for user saved searches."""

    __tablename__ = "saved_searches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Search criteria (stored as JSON)
    filters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Alert settings
    alert_frequency: Mapped[str] = mapped_column(
        String(20), default="daily", nullable=False
    )  # instant, daily, weekly, none
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_new: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_price_drop: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # What the owner has been told about: listing id -> the price at that moment.
    # Empty until the first look, which mails nothing.
    alert_seen: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    alert_checked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    use_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", backref="saved_searches")

    def __repr__(self) -> str:
        return f"<SavedSearchDB(id={self.id}, user_id={self.user_id}, name={self.name})>"


class CollectionDB(Base):
    """Database model for user property collections (folders for favorites)."""

    __tablename__ = "collections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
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
    user: Mapped["User"] = relationship("User", backref="collections")
    favorites: Mapped[list["FavoriteDB"]] = relationship(
        "FavoriteDB", back_populates="collection", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_collections_user_default", "user_id", "is_default"),)

    def __repr__(self) -> str:
        return f"<CollectionDB(id={self.id}, user_id={self.user_id}, name={self.name})>"


class FavoriteDB(Base):
    """Database model for user property favorites."""

    __tablename__ = "favorites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[str] = mapped_column(
        String(255),  # String to match ChromaDB document IDs
        nullable=False,
        index=True,
    )
    collection_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("collections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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
    user: Mapped["User"] = relationship("User", backref="favorites")
    collection: Mapped[Optional["CollectionDB"]] = relationship(
        "CollectionDB", back_populates="favorites"
    )

    # Unique constraint: one user can favorite a property once
    __table_args__ = (Index("uq_favorites_user_property", "user_id", "property_id", unique=True),)

    def __repr__(self) -> str:
        return f"<FavoriteDB(id={self.id}, user_id={self.user_id}, property_id={self.property_id})>"


class FilterPresetDB(Base):
    """Database model for user filter presets (Task #75: Advanced Filter Presets).

    Stores saveable filter combinations for quick access to common search patterns.
    Unlike SavedSearchDB, presets are lightweight and focused on quick UI access
    without alert/notification overhead.
    """

    __tablename__ = "filter_presets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Filter configuration (stored as JSON)
    # Keys: city, min_price, max_price, rooms, property_type, has_parking, etc.
    filters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Default preset flag (only one per user)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Usage tracking for analytics/sorting
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    use_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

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
    user: Mapped["User"] = relationship("User", backref="filter_presets")

    def __repr__(self) -> str:
        return f"<FilterPresetDB(id={self.id}, user_id={self.user_id}, name={self.name})>"
