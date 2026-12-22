"""CMA, audit log and search feedback schemas."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

# =============================================================================
# CMA (Comparative Market Analysis) Schemas (Task #85)
# =============================================================================

# Type literals
CMAStatusType = Literal["draft", "completed", "expired"]
CMAAdjustmentCategoryType = Literal[
    "location", "size", "age", "condition", "amenities", "floor", "market"
]


class CMAAdjustmentModel(BaseModel):
    """Schema for a single CMA adjustment."""

    category: str = Field(..., description="Adjustment category")
    description: str = Field(..., description="Human-readable description")
    subject_value: Optional[str] = Field(None, description="Subject property value")
    comp_value: Optional[str] = Field(None, description="Comparable property value")
    adjustment_percent: float = Field(..., description="Adjustment percentage")
    adjustment_amount: float = Field(..., description="Adjustment in currency")
    confidence: float = Field(1.0, ge=0, le=1, description="Confidence level 0-1")

    model_config = {"from_attributes": True}


class CMAComparableResponse(BaseModel):
    """Schema for a comparable property in CMA."""

    property_id: str
    address: Optional[str] = None
    city: str
    district: Optional[str] = None
    price: float
    price_per_sqm: float
    currency: Optional[str] = Field(None, description="Currency of the price, e.g. PLN")
    area_sqm: Optional[float] = None
    rooms: Optional[float] = None
    year_built: Optional[int] = None
    property_type: str
    listing_date: Optional[datetime] = None
    listing_url: Optional[str] = None
    image_url: Optional[str] = None

    # Scoring
    similarity_score: float = Field(..., ge=0, le=100, description="Overall similarity score 0-100")
    score_breakdown: dict[str, float] = Field(
        default_factory=dict, description="Score breakdown by category"
    )
    distance_km: float = Field(0.0, description="Distance from subject in km")

    # Adjustments
    adjustments: list[CMAAdjustmentModel] = Field(default_factory=list)
    total_adjustment_percent: float = Field(0.0, description="Total adjustment percentage")
    total_adjustment_amount: float = Field(0.0, description="Total adjustment amount")
    adjusted_price: float = Field(..., description="Final adjusted price")

    model_config = {"from_attributes": True}


class CMAValuationResponse(BaseModel):
    """Schema for CMA valuation summary."""

    estimated_value: float = Field(..., description="Final estimated market value")
    value_range_low: float = Field(..., description="Conservative estimate (low)")
    value_range_high: float = Field(..., description="Optimistic estimate (high)")
    confidence_score: float = Field(..., ge=0, le=100, description="Confidence 0-100")
    price_per_sqm: float = Field(..., description="Estimated price per sqm")

    # Methodology
    method: str = Field(
        default="adjusted_comparable_sales",
        description="Valuation method used",
    )
    comparables_count: int = Field(..., ge=0, description="Number of comparables used")
    avg_adjusted_price: float = Field(0.0, description="Average of adjusted prices")
    median_adjusted_price: float = Field(0.0, description="Median of adjusted prices")
    std_deviation: float = Field(0.0, description="Standard deviation")

    model_config = {"from_attributes": True}


class CMAReportCreate(BaseModel):
    """Schema for creating a CMA report."""

    subject_property_id: str = Field(..., description="Subject property ID")
    comparable_ids: Optional[list[str]] = Field(
        None,
        max_length=10,
        description="Pre-selected comparable IDs. Auto-select if empty.",
    )
    max_distance_km: float = Field(
        default=5.0, ge=0.5, le=50, description="Max search radius in km"
    )
    min_comparables: int = Field(default=3, ge=3, le=10, description="Minimum comparables required")
    max_comparables: int = Field(
        default=6, ge=3, le=10, description="Maximum comparables to include"
    )
    include_pending: bool = Field(
        default=False,
        description="Include pending/under-offer listings",
    )
    custom_adjustments: Optional[dict[str, float]] = Field(
        None,
        description="Override default adjustment factors",
    )
    notes: Optional[str] = Field(None, max_length=2000, description="Additional notes")


class SharedCMAReportResponse(BaseModel):
    """A CMA report as anyone with its link sees it. It does not name the owner."""

    id: str
    status: CMAStatusType

    # Subject property
    subject_property_id: str
    subject_address: Optional[str] = None
    subject_city: str
    subject_district: Optional[str] = None
    subject_price: Optional[float] = None  # Current asking price
    subject_currency: Optional[str] = None  # Every amount in the report is in it
    subject_area_sqm: Optional[float] = None
    subject_rooms: Optional[float] = None
    subject_year_built: Optional[int] = None
    subject_property_type: str
    subject_energy_rating: Optional[str] = None
    subject_amenities: dict[str, bool] = Field(default_factory=dict)

    # Comparables
    comparables: list[CMAComparableResponse] = Field(default_factory=list)

    # Valuation
    valuation: CMAValuationResponse

    # Market context
    market_trend: Optional[str] = None  # rising, falling, stable
    market_avg_price_per_sqm: Optional[float] = None
    market_inventory_days: Optional[int] = None

    # Metadata
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    expires_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class CMAReportResponse(SharedCMAReportResponse):
    """A CMA report as its owner sees it."""

    user_id: str
    share_token: Optional[str] = Field(None, description="Set while the report has a link")


class CMAShareResponse(BaseModel):
    """The secret part of a report's link."""

    share_token: str


class CMAReportListResponse(BaseModel):
    """Schema for paginated list of CMA reports."""

    items: list[CMAReportResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ComparableSearchRequest(BaseModel):
    """Schema for searching comparable properties."""

    property_id: str = Field(..., description="Subject property ID")
    max_distance_km: float = Field(default=5.0, ge=0.5, le=50)
    min_score: float = Field(default=50.0, ge=0, le=100)
    max_results: int = Field(default=10, ge=1, le=20)
    require_same_listing_type: bool = Field(default=True)


class ComparableSearchResponse(BaseModel):
    """Schema for comparable search results."""

    subject_property_id: str
    comparables: list[CMAComparableResponse]
    total_found: int
    search_params: dict[str, Any]


# =============================================================================
# Audit Log Schemas (Task #95)
# =============================================================================


class AuditLogEntryResponse(BaseModel):
    """Schema for a single audit log entry."""

    id: str
    actor_id: Optional[str] = None
    actor_email: Optional[str] = None
    actor_role: Optional[str] = None
    action: str
    resource: Optional[str] = None
    details: dict[str, Any] = {}
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    request_id: Optional[str] = None
    prev_hash: str
    entry_hash: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    """Schema for paginated audit log list."""

    items: list[AuditLogEntryResponse]
    total: int
    limit: int
    offset: int


class ChainVerificationResponse(BaseModel):
    """Schema for hash-chain verification result.

    `valid` says whether the checked entries are one unbroken line.
    `integrity_valid` says whether every entry's own hash still matches its
    content - the tamper-evidence claim, which stays true for a log that
    forked under concurrency. `fork_count` says where the chain branched.
    """

    valid: bool
    checked_count: int
    broken_count: int
    broken_entries: list[dict[str, Any]]
    integrity_valid: bool = True
    fork_count: int = 0


# ============================================================================
# Task #118: Search Feedback & Relevance Rating
# ============================================================================


class FeedbackCreate(BaseModel):
    """Schema for submitting a search result rating."""

    query: str = Field(
        ..., min_length=1, max_length=1000, description="Search query that produced the result"
    )
    property_id: str = Field(..., min_length=1, max_length=100, description="Rated property ID")
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 (poor) to 5 (excellent)")

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: int) -> int:
        if v < 1 or v > 5:
            raise ValueError("Rating must be between 1 and 5")
        return v


class FeedbackResponse(BaseModel):
    """Schema for a submitted rating response."""

    id: str
    query: str
    property_id: str
    rating: int
    created_at: datetime

    model_config = {"from_attributes": True}


class RelevanceMetrics(BaseModel):
    """Aggregated relevance metrics for admin dashboard."""

    avg_rating: float = Field(..., description="Average rating across all feedback")
    total_ratings: int = Field(..., description="Total number of ratings")
    positive_pct: float = Field(..., description="Percentage of ratings 4-5 (positive)")
    ratings_by_score: dict[str, int] = Field(
        default_factory=dict, description="Count of ratings grouped by score (1-5)"
    )
