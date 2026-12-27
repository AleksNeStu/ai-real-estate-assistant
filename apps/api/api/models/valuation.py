"""Valuation, forecast, neighbourhood, commute and place models."""

from datetime import date
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from utils.exporters import ExportFormat

from .search import SearchRequest


class ValuationRequest(BaseModel):
    """A valuation, either of a catalogue property or of an address.

    The address form is what the official register can answer: the city and
    the street it compares, and the area it scales.
    """

    property_id: Optional[str] = None
    city: Optional[str] = None
    street: Optional[str] = None
    area_sqm: Optional[float] = None
    rooms: Optional[int] = None


class ValuationComparable(BaseModel):
    """One sale the valuation stands on."""

    address: str
    area_sqm: float
    price: float
    price_per_sqm: float
    transaction_date: str
    rooms: Optional[int] = None
    floor: Optional[int] = None
    deed_reference: Optional[str] = None


class ValuationResponse(BaseModel):
    property_id: Optional[str] = None
    estimated_value: float
    currency: str = "PLN"
    source: str = "simple"
    confidence: Optional[str] = None
    sample_size: Optional[int] = None
    comparison_area: Optional[str] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    price_per_sqm_median: Optional[float] = None
    low: Optional[float] = None
    high: Optional[float] = None
    notes: List[str] = Field(default_factory=list)
    comparables: List[ValuationComparable] = Field(default_factory=list)


class PriceForecastRequest(BaseModel):
    """Request for AI price forecast.

    Either property_id OR property_features must be provided.
    """

    property_id: Optional[str] = Field(
        default=None, description="Existing property id (resolved from vector store)"
    )
    property_features: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Free-form property features for hypothetical scenarios",
    )
    horizon_years: List[int] = Field(
        default_factory=lambda: [1, 3, 5],
        description="Forecast horizons in years (each must be in [1, 10])",
    )


class ForecastPointResponse(BaseModel):
    years_ahead: int
    estimated_value: float
    lower_bound: float
    upper_bound: float


class PriceForecastResponse(BaseModel):
    current_estimate: float
    currency: str = "EUR"
    horizon_years: List[int]
    forecast: List[ForecastPointResponse]
    confidence: float
    drivers: List[str] = Field(default_factory=list)
    explanation: str
    comparables_used: int = 0
    median_price_per_sqm: Optional[float] = None
    neighborhood_median_price_per_sqm: Optional[float] = None
    disclaimer: str = (
        "AI estimate, not a formal appraisal. Forecasts are scenario-based "
        "and depend on market conditions that may change."
    )


class NeighborhoodSummaryRequest(BaseModel):
    city: Optional[str] = None
    neighborhood: Optional[str] = None
    property_type: Optional[str] = None
    rooms: Optional[float] = None
    area_sqm: Optional[float] = None
    language: str = "en"
    max_sentences: int = Field(default=3, ge=1, le=5)


class NeighborhoodSummaryResponse(BaseModel):
    summary: str
    language: str = "en"


class ExportPropertiesRequest(BaseModel):
    format: ExportFormat
    property_ids: Optional[List[str]] = None
    search: Optional[SearchRequest] = None

    columns: Optional[List[str]] = None
    include_header: bool = True
    csv_delimiter: str = ","
    csv_decimal: str = "."

    include_summary: bool = True
    include_statistics: bool = True
    include_metadata: bool = True
    pretty: bool = True
    max_properties: Optional[int] = None

    @model_validator(mode="after")
    def validate_input(self) -> "ExportPropertiesRequest":
        if not self.property_ids and self.search is None:
            raise ValueError("Either property_ids or search must be provided")
        if len(self.csv_delimiter) != 1 or self.csv_delimiter in ("\n", "\r"):
            raise ValueError("csv_delimiter must be a single non-newline character")
        if len(self.csv_decimal) != 1 or self.csv_decimal in ("\n", "\r"):
            raise ValueError("csv_decimal must be a single non-newline character")
        return self


class FactorDetail(BaseModel):
    """Detailed breakdown for a scoring factor.

    A factor nobody could measure carries no normalized score and no
    weighted score - it has no score to normalize or to weigh.
    """

    raw_value: Optional[float] = Field(None, description="Original measurement value")
    unit: str = Field(default="", description="Unit of measurement (e.g., 'count', 'AQI')")
    normalized_score: Optional[float] = Field(
        None, ge=0, le=100, description="Normalized score 0-100"
    )
    weight: float = Field(..., ge=0, le=1, description="Weight in overall score")
    weighted_score: Optional[float] = Field(None, description="Score × weight")
    data_source: str = Field(default="", description="Source of the data")
    confidence: float = Field(default=0.5, ge=0, le=1, description="Data quality confidence 0-1")


class CityComparison(BaseModel):
    """Comparison to city average scores."""

    city_name: str
    city_average_score: float = Field(..., description="City's overall average score")
    percentile: int = Field(..., ge=0, le=100, description="Property's percentile in city")
    better_than: List[str] = Field(
        default_factory=list, description="Factors better than city average"
    )
    worse_than: List[str] = Field(
        default_factory=list, description="Factors worse than city average"
    )
    factor_comparison: Optional[Dict[str, Dict[str, float]]] = Field(
        None, description="Detailed factor-by-factor comparison"
    )


class NearbyPOI(BaseModel):
    """A nearby point of interest."""

    id: str
    name: Optional[str] = None
    type: str
    category: str = Field(..., description="Category: school, amenity, green_space, transport")
    latitude: float
    longitude: float
    distance_m: Optional[float] = Field(None, description="Distance in meters")


class NearbyPOIs(BaseModel):
    """Collection of nearby POIs for map visualization."""

    schools: List[NearbyPOI] = Field(default_factory=list)
    amenities: List[NearbyPOI] = Field(default_factory=list)
    green_spaces: List[NearbyPOI] = Field(default_factory=list)
    transport_stops: List[NearbyPOI] = Field(default_factory=list)
    police_stations: List[NearbyPOI] = Field(default_factory=list)


class NeighborhoodQualityRequest(BaseModel):
    """Request model for neighborhood quality analysis."""

    property_id: str = Field(..., min_length=1, description="Property ID to analyze")
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude coordinate")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude coordinate")
    city: Optional[str] = Field(None, description="City name for data enrichment")
    neighborhood: Optional[str] = Field(None, description="Neighborhood name")
    custom_weights: Optional[Dict[str, float]] = Field(
        None,
        description="Custom weights for scoring factors (must sum to 1.0)",
    )
    compare_to_city_average: bool = Field(
        True,
        description="Include comparison to city average scores",
    )
    include_pois: bool = Field(
        True,
        description="Include nearby POIs for map visualization",
    )


class NeighborhoodQualityResponse(BaseModel):
    """Response model for neighborhood quality analysis.

    A factor that could not be measured carries no score. The reason it
    carries none is in `components_without_data` - the same answer the
    tool gives, so a factor nobody measured is never reported as a zero.
    """

    property_id: str
    overall_score: Optional[float] = Field(
        None, ge=0, le=100, description="Overall neighborhood quality score (0-100)"
    )
    # Core factors (existing)
    safety_score: Optional[float] = Field(None, ge=0, le=100, description="Safety score (0-100)")
    schools_score: Optional[float] = Field(None, ge=0, le=100, description="Schools score (0-100)")
    amenities_score: Optional[float] = Field(
        None, ge=0, le=100, description="Amenities score (0-100)"
    )
    walkability_score: Optional[float] = Field(
        None, ge=0, le=100, description="Walkability score (0-100)"
    )
    green_space_score: Optional[float] = Field(
        None, ge=0, le=100, description="Green space score (0-100)"
    )
    # New factors
    air_quality_score: Optional[float] = Field(
        None, ge=0, le=100, description="Air quality score (0-100)"
    )
    noise_level_score: Optional[float] = Field(
        None, ge=0, le=100, description="Noise level/quietness score (0-100)"
    )
    public_transport_score: Optional[float] = Field(
        None, ge=0, le=100, description="Public transport accessibility score (0-100)"
    )
    # Detailed breakdown
    score_breakdown: Dict[str, float] = Field(
        default_factory=dict, description="Detailed scoring breakdown with weights"
    )
    factor_details: Optional[Dict[str, FactorDetail]] = Field(
        None, description="Detailed information for each factor"
    )
    # The factors that could not be measured, and why
    components_without_data: Dict[str, str] = Field(
        default_factory=dict, description="The factors that could not be measured, and the reason"
    )
    # City comparison
    city_comparison: Optional[CityComparison] = Field(
        None, description="Comparison to city average scores"
    )
    # POIs for map
    nearby_pois: Optional[NearbyPOIs] = Field(None, description="Nearby POIs for map visualization")
    # Metadata
    data_sources: List[str] = Field(
        default_factory=list, description="Data sources used for scoring"
    )
    data_freshness: Optional[Dict[str, str]] = Field(
        None, description="Timestamp of data fetch per source"
    )
    # Location
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    city: Optional[str] = None
    neighborhood: Optional[str] = None


class CommuteTimeRequest(BaseModel):
    """Request model for commute time analysis."""

    property_id: str = Field(..., min_length=1, description="Property ID to analyze commute from")
    destination_lat: float = Field(..., ge=-90, le=90, description="Destination latitude")
    destination_lon: float = Field(..., ge=-180, le=180, description="Destination longitude")
    mode: str = Field(
        default="transit",
        description="Commute mode: 'driving', 'walking', 'bicycling', or 'transit'",
    )
    destination_name: Optional[str] = Field(
        None, description="Optional destination name for display"
    )
    departure_time: Optional[str] = Field(
        None, description="Optional departure time as ISO string (e.g., '2024-01-15T08:30:00')"
    )


class CommuteTimeResult(BaseModel):
    """Single property commute time result."""

    property_id: str
    origin_lat: float
    origin_lon: float
    destination_lat: float
    destination_lon: float
    destination_name: Optional[str] = None
    duration_seconds: int = Field(..., description="Commute duration in seconds")
    duration_text: str = Field(..., description="Human-readable duration (e.g., '45m')")
    distance_meters: int = Field(..., description="Distance in meters")
    distance_text: str = Field(..., description="Human-readable distance (e.g., '12.5km')")
    mode: str
    polyline: Optional[str] = Field(None, description="Encoded polyline for route visualization")
    arrival_time: Optional[str] = None
    departure_time: Optional[str] = None


class CommuteTimeResponse(BaseModel):
    """Response model for commute time analysis."""

    result: CommuteTimeResult


class CommuteRankingRequest(BaseModel):
    """Request model for commute-based property ranking."""

    property_ids: str = Field(
        ..., min_length=1, description="Comma-separated list of property IDs to rank"
    )
    destination_lat: float = Field(..., ge=-90, le=90, description="Destination latitude")
    destination_lon: float = Field(..., ge=-180, le=180, description="Destination longitude")
    mode: str = Field(
        default="transit",
        description="Commute mode: 'driving', 'walking', 'bicycling', or 'transit'",
    )
    destination_name: Optional[str] = Field(
        None, description="Optional destination name for display"
    )
    departure_time: Optional[str] = Field(
        None, description="Optional departure time as ISO string (e.g., '2024-01-15T08:30:00')"
    )


class CommuteRankingResponse(BaseModel):
    """Response model for commute-based property ranking."""

    destination_name: Optional[str] = None
    destination_lat: float
    destination_lon: float
    mode: str
    rankings: List[CommuteTimeResult]
    count: int = Field(..., description="Number of properties ranked")
    fastest_duration_seconds: Optional[int] = None
    slowest_duration_seconds: Optional[int] = None


class PlaceDistrictResponse(BaseModel):
    """One district of a city, and the link that names it."""

    name: str
    slug: str


class PlaceSummaryResponse(BaseModel):
    """One place with a page of prices."""

    name: str
    slug: str
    register_city: str = Field(..., description="The name in capitals, as the register writes it")
    kind: Literal["city", "county"] = "city"
    region: str = Field("", description="The voivodeship")
    sales: int = Field(0, description="Resales of the last two years")
    last_sale: Optional[date] = None
    districts: List[PlaceDistrictResponse] = Field(default_factory=list)


class PlaceCatalogueResponse(BaseModel):
    """Every place with a page: the big cities, the other towns, then the counties."""

    places: List[PlaceSummaryResponse] = Field(default_factory=list)


class PlaceSizeResponse(BaseModel):
    """What a square metre costs in flats of one size."""

    model_config = ConfigDict(from_attributes=True)

    area_from: int
    area_to: Optional[int] = Field(None, description="Up to, and not including. None: no end")
    median_price_per_sqm: float
    sales: int


class PlaceYearResponse(BaseModel):
    """What a square metre cost in twelve months, and the days of the sales it is from."""

    model_config = ConfigDict(from_attributes=True)

    first_day: date
    last_day: date
    median_price_per_sqm: float
    sales: int


class PlaceTownResponse(BaseModel):
    """One town of a county. Without a slug it has no page of its own."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    slug: str = ""
    median_price_per_sqm: float
    sales: int


class PlaceAccuracyResponse(BaseModel):
    """How far the full analysis of a flat was from the prices paid in this county."""

    model_config = ConfigDict(extra="ignore")

    tested: int
    answered: float = Field(..., description="The part of them that had enough sales like it")
    median_error: float = Field(..., description="Half of the answers were closer than this")


class PlaceFiguresResponse(BaseModel):
    """What the register says about a place, and on what evidence.

    A place has no single flat to price, so there is no estimate here: the
    price a square metre costs there, the sales the figure is measured on,
    the period those sales cover and the sales themselves.
    """

    place: str
    slug: str
    kind: Literal["city", "county"] = "city"
    region: str = Field("", description="The voivodeship")
    district: str = ""
    district_slug: str = ""
    streets: List[str] = Field(
        default_factory=list, description="Of a district: the streets its figures come from"
    )
    median_price_per_sqm: Optional[float] = None
    first_quartile_price_per_sqm: Optional[float] = None
    third_quartile_price_per_sqm: Optional[float] = None
    currency: str = "PLN"
    source: str = "rcn"
    confidence: Optional[str] = None
    sample_size: int = 0
    registered_count: Optional[int] = None
    comparison_area: Optional[str] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    notes: List[str] = Field(default_factory=list)
    comparables: List[ValuationComparable] = Field(default_factory=list)
    districts: List[PlaceDistrictResponse] = Field(default_factory=list)
    by_size: List[PlaceSizeResponse] = Field(default_factory=list)
    by_year: List[PlaceYearResponse] = Field(
        default_factory=list, description="The last twelve months, then the twelve before"
    )
    towns: List[PlaceTownResponse] = Field(default_factory=list, description="Of a county")
    county: Optional[PlaceDistrictResponse] = Field(
        None, description="The county of a town, when it has a page"
    )
    accuracy: Optional[PlaceAccuracyResponse] = None
