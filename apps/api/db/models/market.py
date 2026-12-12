"""Price snapshot, market anomaly and price register models."""

from datetime import UTC, date, datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from db.database import Base


class PriceSnapshot(Base):
    """Database model for property price snapshots (price history tracking)."""

    __tablename__ = "price_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    property_id: Mapped[str] = mapped_column(
        String(255),  # String to match ChromaDB document IDs
        nullable=False,
        index=True,
    )
    price: Mapped[float] = mapped_column(Float, nullable=False)
    price_per_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # ingestion source
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    # Composite index for efficient queries
    __table_args__ = (Index("ix_price_snapshots_property_recorded", "property_id", "recorded_at"),)

    def __repr__(self) -> str:
        return f"<PriceSnapshot(property_id={self.property_id}, price={self.price}, recorded_at={self.recorded_at})>"


class MarketAnomaly(Base):
    """Database model for detected market anomalies."""

    __tablename__ = "market_anomalies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # Anomaly classification
    anomaly_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # price_spike, price_drop, volume_spike, volume_drop
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # low, medium, high, critical

    # Scope (what entity has the anomaly)
    scope_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # property, city, district, market
    scope_id: Mapped[str] = mapped_column(
        String(255), nullable=False
    )  # property_id, city name, district name

    # Detection details
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    algorithm: Mapped[str] = mapped_column(String(50), nullable=False)  # z_score, iqr, seasonal
    threshold_used: Mapped[float] = mapped_column(Float, nullable=False)

    # Anomaly data
    metric_name: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # price, price_per_sqm, volume
    expected_value: Mapped[float] = mapped_column(Float, nullable=False)
    actual_value: Mapped[float] = mapped_column(Float, nullable=False)
    deviation_percent: Mapped[float] = mapped_column(Float, nullable=False)
    z_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Time periods for comparison
    baseline_period_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    baseline_period_end: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    comparison_period_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    comparison_period_end: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Alert tracking
    alert_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alert_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dismissed_by: Mapped[Optional[str]] = mapped_column(
        String(36), nullable=True
    )  # user_id who dismissed
    dismissed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Additional context (property details, related anomalies, etc.)
    context: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Indexes for efficient queries
    __table_args__ = (
        Index("ix_anomalies_scope_detected", "scope_type", "scope_id", "detected_at"),
        Index("ix_anomalies_severity", "severity"),
        Index("ix_anomalies_type", "anomaly_type"),
    )

    def __repr__(self) -> str:
        return f"<MarketAnomaly(id={self.id}, type={self.anomaly_type}, severity={self.severity}, scope={self.scope_type}:{self.scope_id})>"


class PropertyTransaction(Base):
    """A sale a notary registered, as the official price register holds it.

    The Rejestr Cen Nieruchomości (RCN) is the only price source in this
    project that is neither an asking price nor an estimate: it is what
    people actually paid, recorded in a deed. The rows are the comparables a
    valuation stands on.

    The register publishes the position of a building in EPSG:2180
    (PL-1992), a local projection in metres — not in degrees. The columns
    therefore say ``2180`` rather than pretending to be a latitude.
    """

    __tablename__ = "property_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    # The register's own identifier for this flat sale.
    external_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    # The transaction the flat was sold in: one deed may sell two flats.
    transaction_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    # The deed it was registered under.
    deed_reference: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    teryt: Mapped[Optional[str]] = mapped_column(String(16), nullable=True, index=True)
    city: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # The same names, folded into a comparable form: the register writes
    # "KRAKÓW", a visitor writes "Kraków", and the database has to find one
    # from the other.
    city_norm: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # The register's export does not carry the district; the column is here
    # because the address of a flat has one and the comparables will want it.
    district: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    street: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    street_norm: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    number: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)

    area_sqm: Mapped[float] = mapped_column(Float, nullable=False)
    rooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    floor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    price_brutto: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="PLN")
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    market_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)

    source: Mapped[str] = mapped_column(String(16), nullable=False, default="rcn", index=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    # PL-1992 (EPSG:2180) metres, as the register gives them.
    x_2180: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    y_2180: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    __table_args__ = (
        Index("ix_property_transactions_city_date", "city_norm", "transaction_date"),
        Index(
            "ix_property_transactions_street_date",
            "city_norm",
            "street_norm",
            "transaction_date",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<PropertyTransaction({self.street} {self.number}, {self.city}, "
            f"{self.price_brutto} {self.currency}, {self.transaction_date})>"
        )
