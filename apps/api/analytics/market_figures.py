"""What the market analysis answers with: the shapes of its figures."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class TrendDirection(str, Enum):
    """Trend direction indicators."""

    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"
    INSUFFICIENT_DATA = "insufficient_data"


@dataclass
class PriceTrend:
    """Price trend analysis result."""

    direction: TrendDirection
    change_percent: float
    average_price: float
    median_price: float
    price_range: tuple[float, float]
    sample_size: int
    confidence: str  # "high", "medium", "low"


@dataclass
class HistoricalPricePoint:
    """Price point for a specific time period."""

    period: str  # e.g., "2023-01" or "2023-Q1"
    start_date: datetime
    end_date: datetime
    average_price: float
    median_price: float
    volume: int
    avg_price_per_sqm: Optional[float] = None
    # The currency the listings of this period are priced in.
    currency: Optional[str] = None


class MarketStatistics(BaseModel):
    """Comprehensive market statistics."""

    total_properties: int = Field(description="Total number of properties")
    average_price: float = Field(description="Average property price")
    median_price: float = Field(description="Median property price")
    min_price: float = Field(description="Minimum price")
    max_price: float = Field(description="Maximum price")
    std_dev: float = Field(description="Standard deviation of prices")

    # Room statistics
    avg_rooms: Optional[float] = Field(description="Average number of rooms")
    avg_area: Optional[float] = Field(None, description="Average area in sqm")

    # Amenity statistics
    # Among the listings that state it. None when no listing does.
    parking_percentage: Optional[float] = Field(description="Percentage with parking")
    garden_percentage: Optional[float] = Field(description="Percentage with garden")
    furnished_percentage: Optional[float] = Field(description="Percentage furnished")

    # Location breakdown
    cities: Dict[str, int] = Field(default_factory=dict, description="Properties by city")
    property_types: Dict[str, int] = Field(default_factory=dict, description="Properties by type")

    # Price per sqm
    avg_price_per_sqm: Optional[float] = Field(None, description="Average price per square meter")


class LocationInsights(BaseModel):
    """Insights for a specific location."""

    city: str
    property_count: int
    avg_price: float
    median_price: float
    avg_price_per_sqm: Optional[float] = None
    most_common_room_count: Optional[float] = None
    amenity_availability: Dict[str, float] = Field(default_factory=dict)
    price_comparison: Optional[str] = None  # "above_average", "below_average", "average"
    # The currency the prices are in - the currency of the listings themselves.
    currency: Optional[str] = None


class PropertyTypeInsights(BaseModel):
    """Insights for a specific property type."""

    property_type: str
    count: int
    avg_price: float
    median_price: float
    avg_rooms: Optional[float]
    avg_area: Optional[float] = None
    popular_locations: List[str] = Field(default_factory=list)
