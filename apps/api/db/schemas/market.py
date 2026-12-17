"""Price history, market trend, area and anomaly schemas."""

from datetime import UTC, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# Price Snapshot Schemas (Task #38: Price History & Trends)
TrendDirectionType = Literal["increasing", "decreasing", "stable", "insufficient_data"]
MarketTrendType = Literal["rising", "falling", "stable", "insufficient_data"]
MarketListingType = Literal["sale", "rent"]
ConfidenceType = Literal["high", "medium", "low"]
IntervalType = Literal["month", "quarter", "year"]


class PriceSnapshotResponse(BaseModel):
    """Schema for a single price snapshot."""

    id: str
    property_id: str
    price: float
    price_per_sqm: Optional[float] = None
    currency: Optional[str] = None
    source: Optional[str] = None
    recorded_at: datetime

    model_config = {"from_attributes": True}


class PriceHistoryResponse(BaseModel):
    """Schema for property price history."""

    property_id: str
    snapshots: list[PriceSnapshotResponse]
    total: int
    current_price: Optional[float] = None
    first_recorded: Optional[datetime] = None
    last_recorded: Optional[datetime] = None
    price_change_percent: Optional[float] = None  # From first to last
    trend: TrendDirectionType


class MarketTrendPoint(BaseModel):
    """Schema for a single point in market trend data."""

    period: str  # e.g., "2024-01", "2024-Q1"
    start_date: datetime
    end_date: datetime
    average_price: float
    median_price: float
    volume: int
    avg_price_per_sqm: Optional[float] = None
    # The currency the prices of this period are in - the interface quotes
    # them in it instead of assuming dollars.
    currency: Optional[str] = None


class MarketTrendsResponse(BaseModel):
    """Schema for market trend data."""

    city: Optional[str] = None
    district: Optional[str] = None
    interval: IntervalType
    data_points: list[MarketTrendPoint]
    trend_direction: TrendDirectionType
    change_percent: Optional[float] = None
    confidence: ConfidenceType
    listing_type: MarketListingType = "sale"
    sample_size: int = Field(0, ge=0, description="Listings the trend is read from")


class MarketIndicatorsResponse(BaseModel):
    """Schema for market indicators."""

    city: Optional[str] = None
    overall_trend: MarketTrendType
    avg_price_change_1m: Optional[float] = None
    avg_price_change_3m: Optional[float] = None
    avg_price_change_6m: Optional[float] = None
    avg_price_change_1y: Optional[float] = None
    total_listings: int
    # None means "not measured", never zero.
    new_listings_7d: Optional[int] = None
    price_drops_7d: Optional[int] = None
    hottest_districts: list[dict[str, Any]]  # Top 5 by median price
    coldest_districts: list[dict[str, Any]]  # Bottom 5 by median price
    listing_type: MarketListingType = "sale"
    sample_size: int = Field(0, ge=0, description="Listings the indicators are read from")


class AreaInsightsResponse(BaseModel):
    """Schema for insights about a single area/city."""

    city: str
    property_count: int
    # None when the area holds no listing of the asked type.
    avg_price: Optional[float] = None
    median_price: Optional[float] = None
    avg_price_per_sqm: Optional[float] = None
    most_common_room_count: Optional[float] = None
    amenity_availability: dict[str, float] = Field(default_factory=dict)
    price_comparison: Optional[str] = None  # "above_average", "below_average", "average"
    # The currency the prices are in - the currency of the listings themselves.
    currency: Optional[str] = None
    district: Optional[str] = None
    listing_type: MarketListingType = "sale"


class AreaComparisonResponse(BaseModel):
    """Schema for comparing two areas side by side."""

    area1: AreaInsightsResponse
    area2: AreaInsightsResponse
    price_difference: Optional[float] = None
    price_difference_percent: Optional[float] = None
    cheaper_area: Optional[str] = None
    more_properties_area: Optional[str] = None
    comparison_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


# = Anomaly-related schemas =
AnomalyType = Literal["price_spike", "price_drop", "volume_spike", "volume_drop", "unusual_pattern"]
AnomalySeverity = Literal["low", "medium", "high", "critical"]
AnomalyScope = Literal["property", "city", "district", "market", "region"]


class AnomalyBase(BaseModel):
    """Base schema for anomaly data."""

    id: str
    anomaly_type: AnomalyType  # type: ignore
    severity: AnomalySeverity  # type: ignore
    scope_type: AnomalyScope  # type: ignore
    scope_id: str
    detected_at: datetime
    algorithm: str
    threshold_used: float
    metric_name: str
    expected_value: float
    actual_value: float
    deviation_percent: float
    z_score: Optional[float] = None
    alert_sent: bool = False
    alert_sent_at: Optional[datetime] = None
    dismissed_by: Optional[str] = None
    dismissed_at: Optional[datetime] = None
    context: dict[str, Any] = Field(default_factory=dict)

    model_config = {"from_attributes": True}


class AnomalyResponse(AnomalyBase):
    """Schema for anomaly response - includes all fields from AnomalyBase."""

    pass


class AnomalyListResponse(BaseModel):
    """Schema for list of anomalies."""

    anomalies: list[AnomalyResponse]
    total: int
    limit: int
    offset: int


class AnomalyStatsResponse(BaseModel):
    """Schema for anomaly statistics."""

    total: int
    by_severity: dict[str, int]
    by_type: dict[str, int]
    undismissed: int


class AnomalyDismissRequest(BaseModel):
    """Schema for dismissing an anomaly."""

    dismissed_by: Optional[str] = None
    reason: Optional[str] = None

    model_config = {"from_attributes": True}
