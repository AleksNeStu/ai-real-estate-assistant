"""Lead, interaction, score, assignment and funnel schemas."""

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# =============================================================================
# Lead Scoring System Schemas (Task #55)
# =============================================================================

LeadStatusType = Literal["new", "contacted", "qualified", "converted", "lost"]
LeadSourceType = Literal[
    "organic", "referral", "ads", "direct", "email", "social", "propvector_waitlist"
]
InteractionType = Literal[
    "search",
    "view",
    "favorite",
    "unfavorite",
    "inquiry",
    "contact",
    "schedule_viewing",
    "share",
    "save_search",
    "download_report",
    "navigation",
]


# = Lead Schemas =


class LeadCreate(BaseModel):
    """Schema for creating a new lead (usually from tracking)."""

    visitor_id: str = Field(
        ..., min_length=1, max_length=36, description="Visitor UUID from cookie"
    )
    user_id: Optional[str] = Field(None, description="Linked user ID if registered")
    email: Optional[EmailStr] = Field(None, description="Lead email address")
    phone: Optional[str] = Field(None, max_length=50, description="Lead phone number")
    name: Optional[str] = Field(None, max_length=255, description="Lead name")
    source: Optional[LeadSourceType] = Field(None, description="Lead source")
    consent_given: bool = Field(default=False, description="GDPR consent status")


class LeadUpdate(BaseModel):
    """Schema for updating lead information."""

    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    name: Optional[str] = Field(None, max_length=255)
    budget_min: Optional[float] = Field(None, ge=0)
    budget_max: Optional[float] = Field(None, ge=0)
    preferred_locations: Optional[list[str]] = None
    status: Optional[LeadStatusType] = None
    consent_given: Optional[bool] = None


class LeadResponse(BaseModel):
    """Schema for lead response."""

    id: str
    visitor_id: str
    user_id: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    name: Optional[str] = None
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    preferred_locations: Optional[list[str]] = None
    status: str
    source: Optional[str] = None
    current_score: int
    first_seen_at: datetime
    last_activity_at: datetime
    created_at: datetime
    updated_at: datetime
    consent_given: bool
    consent_at: Optional[datetime] = None

    # Computed fields
    assigned_agent_id: Optional[str] = None
    assigned_agent_name: Optional[str] = None

    model_config = {"from_attributes": True}


class LeadWithScoreResponse(LeadResponse):
    """Schema for lead response with latest score breakdown."""

    latest_score: Optional["LeadScoreResponse"] = None
    interaction_count: int = 0
    # The prioritized breakdown that `POST /leads` computes. The endpoint has
    # always passed this value, but the model never declared the field, so
    # pydantic (extra='ignore') dropped it and the client received a lead with
    # no priority score — while the endpoint's own summary promised one.
    # Declared here so the response matches what the endpoint advertises.
    priority_score: Optional["PrioritizedScoreResponse"] = None


class LeadListResponse(BaseModel):
    """Schema for paginated list of leads."""

    items: list[LeadWithScoreResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class LeadDetailResponse(LeadWithScoreResponse):
    """Schema for detailed lead response with interactions."""

    recent_interactions: list["LeadInteractionResponse"] = []
    score_history: list["LeadScoreResponse"] = []


# = Lead Interaction Schemas =


class CitySaleStats(BaseModel):
    """The sale prices of a city - never mixed with rents."""

    count: int = Field(0, ge=0, description="Sale listings the numbers are read from")
    median_price: Optional[float] = Field(None, description="Median sale price")
    median_price_per_sqm: Optional[float] = Field(None, description="Median price per m²")
    min_price: Optional[float] = Field(None, description="Lowest sale price")
    max_price: Optional[float] = Field(None, description="Highest sale price")


class CityRentStats(BaseModel):
    """The rents of a city - never mixed with sale prices."""

    count: int = Field(0, ge=0, description="Rent listings the numbers are read from")
    median_rent: Optional[float] = Field(None, description="Median monthly rent")


class CityPeriod(BaseModel):
    """The dates the city's listings span."""

    from_: Optional[date] = Field(None, alias="from", description="Earliest listing date")
    to: Optional[date] = Field(None, description="Latest listing date")

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)


class CityCount(BaseModel):
    """How many properties a city holds, and what they cost."""

    name: str = Field(..., description="City name")
    count: int = Field(0, ge=0, description="Properties in the city")
    sale: Optional[CitySaleStats] = Field(None, description="Sale prices, null without sales")
    rent: Optional[CityRentStats] = Field(None, description="Rents, null without rentals")
    currency: Optional[str] = Field(None, description="The currency the prices are in")
    period: CityPeriod = Field(default_factory=CityPeriod, description="The dates spanned")


class CatalogueStatsResponse(BaseModel):
    """What the catalogue holds - the numbers the landing page shows."""

    total: int = Field(0, ge=0, description="Properties in the catalogue")
    agents: int = Field(0, ge=0, description="Agents in the catalogue")
    cities: list[CityCount] = Field(default_factory=list, description="Properties per city")
    currencies: list[str] = Field(default_factory=list, description="Currencies in the catalogue")


class CitySaleListing(BaseModel):
    """One sale listing of a city, for the price-range control and its map."""

    id: str = Field(..., description="Listing id")
    title: Optional[str] = Field(None, description="Listing title")
    price: float = Field(..., gt=0, description="Sale price")
    currency: Optional[str] = Field(None, description="Currency of the price")
    area_sqm: Optional[float] = Field(None, description="Area in m²")
    rooms: Optional[float] = Field(None, description="Room count")
    district: Optional[str] = Field(None, description="District")
    property_type: Optional[str] = Field(None, description="Property type")
    lat: Optional[float] = Field(None, description="Latitude")
    lon: Optional[float] = Field(None, description="Longitude")


class CitySaleListingsResponse(BaseModel):
    """The sale listings of one city."""

    city: str = Field(..., description="The city as the catalogue spells it")
    currency: Optional[str] = Field(None, description="The currency the prices are in")
    listings: list[CitySaleListing] = Field(
        default_factory=list, description="Sale listings, cheapest first"
    )


class OutboundClickRequest(BaseModel):
    """A click that leaves the site."""

    target: str = Field(..., min_length=1, max_length=200, description="Where the click went")
    slot: Optional[str] = Field(None, max_length=200, description="The slot on the page")
    campaign: Optional[str] = Field(None, max_length=100, description="The campaign it belongs to")
    visitor_id: str = Field(
        "anonymous", min_length=1, max_length=36, description="Visitor UUID from the cookie"
    )
    page_url: Optional[str] = Field(None, max_length=500, description="The page it happened on")
    locale: Optional[str] = Field(
        None, max_length=20, description="The locale of the page the click happened on"
    )


class TrackInteractionRequest(BaseModel):
    """Schema for tracking a lead interaction."""

    visitor_id: str = Field(
        ..., min_length=1, max_length=36, description="Visitor UUID from cookie"
    )
    interaction_type: InteractionType = Field(..., description="Type of interaction")
    property_id: Optional[str] = Field(
        None, max_length=255, description="Property ID if applicable"
    )
    search_query: Optional[str] = Field(None, max_length=1000, description="Search query if search")
    metadata: Optional[dict[str, Any]] = Field(None, description="Additional context")
    session_id: Optional[str] = Field(None, max_length=36, description="Session ID")
    page_url: Optional[str] = Field(None, max_length=500, description="Current page URL")
    referrer: Optional[str] = Field(None, max_length=500, description="Referrer URL")
    time_spent_seconds: Optional[int] = Field(None, ge=0, description="Time on page")
    locale: Optional[str] = Field(
        None, max_length=20, description="The locale of the page the interaction happened on"
    )


class LeadInteractionResponse(BaseModel):
    """Schema for lead interaction response."""

    id: str
    lead_id: str
    interaction_type: str
    property_id: Optional[str] = None
    search_query: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None
    session_id: Optional[str] = None
    page_url: Optional[str] = None
    time_spent_seconds: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class LeadInteractionListResponse(BaseModel):
    """Schema for paginated list of interactions."""

    items: list[LeadInteractionResponse]
    total: int
    page: int
    page_size: int


# = Lead Score Schemas =


class LeadScoreResponse(BaseModel):
    """Schema for lead score response with breakdown."""

    id: str
    lead_id: str
    total_score: int = Field(..., ge=0, le=100, description="Total score 0-100")
    search_activity_score: int = Field(..., ge=0, le=100)
    engagement_score: int = Field(..., ge=0, le=100)
    intent_score: int = Field(..., ge=0, le=100)
    score_factors: dict[str, Any] = Field(default_factory=dict)
    recommendations: Optional[list[str]] = None
    model_version: str
    calculated_at: datetime

    model_config = {"from_attributes": True}


class LeadScoreBreakdown(BaseModel):
    """Schema for detailed score breakdown explanation."""

    total_score: int
    components: dict[str, int] = Field(
        ...,
        description="Component scores: search_activity, engagement, intent",
    )
    factors: dict[str, Any] = Field(
        ...,
        description="Raw factors: search_count, view_count, favorite_count, etc.",
    )
    weights: dict[str, float] = Field(
        ...,
        description="Weights used for each component",
    )
    recommendations: list[str] = Field(
        default_factory=list,
        description="AI-generated recommendations",
    )
    percentile: Optional[float] = Field(
        None,
        description="Percentile rank among all leads",
    )


# = Agent Assignment Schemas =


class AgentAssignmentCreate(BaseModel):
    """Schema for assigning an agent to a lead."""

    agent_id: str = Field(..., description="User ID of the agent")
    notes: Optional[str] = Field(None, max_length=2000, description="Assignment notes")
    is_primary: bool = Field(default=False, description="Is this the primary agent?")


class AgentAssignmentUpdate(BaseModel):
    """Schema for updating an assignment."""

    notes: Optional[str] = Field(None, max_length=2000)
    is_primary: Optional[bool] = None
    is_active: Optional[bool] = None


class AgentAssignmentResponse(BaseModel):
    """Schema for agent assignment response."""

    id: str
    lead_id: str
    agent_id: str
    agent_name: Optional[str] = None
    agent_email: Optional[str] = None
    assigned_at: datetime
    assigned_by: Optional[str] = None
    notes: Optional[str] = None
    is_primary: bool
    is_active: bool

    model_config = {"from_attributes": True}


# = Lead Filters and Query Schemas =


class LeadFilters(BaseModel):
    """Schema for filtering leads."""

    status: Optional[LeadStatusType] = None
    score_min: Optional[int] = Field(None, ge=0, le=100)
    score_max: Optional[int] = Field(None, ge=0, le=100)
    source: Optional[LeadSourceType] = None
    assigned_agent_id: Optional[str] = None
    has_email: Optional[bool] = None
    has_phone: Optional[bool] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
    last_activity_after: Optional[datetime] = None
    search_query: Optional[str] = Field(None, max_length=255, description="Search in name/email")


class LeadSortOptions(BaseModel):
    """Schema for sorting leads."""

    sort_by: Literal["score", "last_activity", "created_at", "name"] = "score"
    sort_order: Literal["asc", "desc"] = "desc"


# = Bulk Operations Schemas =


class BulkAssignRequest(BaseModel):
    """Schema for bulk assigning leads to an agent."""

    lead_ids: list[str] = Field(..., min_length=1, max_length=100)
    agent_id: str
    notes: Optional[str] = None


class BulkStatusUpdateRequest(BaseModel):
    """Schema for bulk updating lead status."""

    lead_ids: list[str] = Field(..., min_length=1, max_length=100)
    status: LeadStatusType


class BulkOperationResponse(BaseModel):
    """Schema for bulk operation response."""

    success_count: int
    failed_count: int
    failed_ids: Optional[list[str]] = None
    message: str


# = Export Schemas =


class LeadExportRequest(BaseModel):
    """Schema for exporting leads."""

    filters: Optional[LeadFilters] = None
    format: Literal["csv", "json"] = "csv"
    include_interactions: bool = False
    include_scores: bool = True


class LeadExportResponse(BaseModel):
    """Schema for export response."""

    download_url: str
    expires_at: datetime
    total_records: int
    format: str


# = Recalculate Scores Schema =


class RecalculateScoresRequest(BaseModel):
    """Schema for triggering score recalculation."""

    lead_ids: Optional[list[str]] = Field(
        None,
        description="Specific lead IDs to recalculate. If None, recalculate all.",
    )
    force: bool = Field(
        default=False,
        description="Force recalculation even if recently calculated",
    )


class RecalculateScoresResponse(BaseModel):
    """Schema for recalculation response."""

    recalculated_count: int
    failed_count: int
    duration_seconds: float
    message: str


# =============================================================================
# Task #113: Prioritized Lead Scoring Schemas
# =============================================================================


class LeadScoreInputSchema(BaseModel):
    """Schema for scoring a lead with budget fit and urgency."""

    budget_min: Optional[float] = Field(None, ge=0, description="Lead minimum budget")
    budget_max: Optional[float] = Field(None, ge=0, description="Lead maximum budget")
    target_price_min: Optional[float] = Field(None, ge=0, description="Target property min price")
    target_price_max: Optional[float] = Field(None, ge=0, description="Target property max price")
    searches: int = Field(0, ge=0, description="Number of searches performed")
    property_views: int = Field(0, ge=0, description="Number of properties viewed")
    favorites: int = Field(0, ge=0, description="Number of favorited properties")
    inquiries: int = Field(0, ge=0, description="Number of inquiries submitted")
    contact_requests: int = Field(0, ge=0, description="Number of contact requests")
    desired_move_date: Optional[str] = Field(
        None,
        max_length=100,
        description="Desired move timeline (e.g., 'asap', '1-3 months', ISO date)",
    )
    days_since_first_seen: int = Field(0, ge=0, description="Days since first seen")
    days_since_last_activity: int = Field(999, ge=0, description="Days since last activity")
    has_email: bool = Field(False, description="Lead has provided email")
    has_phone: bool = Field(False, description="Lead has provided phone")
    has_name: bool = Field(False, description="Lead has provided name")
    source: Optional[str] = Field(None, max_length=100, description="Lead source")
    agent_id: Optional[str] = Field(None, max_length=36, description="Assigned agent ID")
    property_id: Optional[str] = Field(None, max_length=255, description="Linked property ID")

    @field_validator("budget_max")
    @classmethod
    def validate_budget_range(cls, v: Optional[float], info) -> Optional[float]:
        """Ensure budget_max >= budget_min when both provided."""
        return v


class PrioritizedScoreResponse(BaseModel):
    """Schema for the prioritized lead scoring response."""

    score: float = Field(..., ge=0, le=100, description="Composite score (0-100)")
    budget_fit: float = Field(..., ge=0, le=100, description="Budget fit score (0-100)")
    urgency: float = Field(..., ge=0, le=100, description="Urgency score (0-100)")
    engagement: float = Field(..., ge=0, le=100, description="Engagement score (0-100)")
    priority_tier: str = Field(..., description="Priority tier: hot, warm, cool, cold")
    factors: dict[str, Any] = Field(default_factory=dict, description="Scoring factors used")
    recommendations: list[str] = Field(
        default_factory=list, description="Actionable recommendations"
    )


# LeadWithScoreResponse references PrioritizedScoreResponse as a forward
# reference, and the earlier model_rebuild() call (line ~1311) runs before this
# class exists — so it could not resolve the annotation then. Rebuild here, now
# that the referenced model is defined, or every instantiation of
# LeadWithScoreResponse raises PydanticUndefinedAnnotation.
# LeadDetailResponse inherits from LeadWithScoreResponse, so it needs the same
# treatment and the same moment.
LeadWithScoreResponse.model_rebuild()
LeadDetailResponse.model_rebuild()


class CreateAndScoreLeadRequest(BaseModel):
    """Schema for creating a lead and immediately scoring it."""

    visitor_id: str = Field(
        ..., min_length=1, max_length=36, description="Visitor UUID from cookie"
    )
    user_id: Optional[str] = Field(None, description="Linked user ID if registered")
    email: Optional[EmailStr] = Field(None, description="Lead email address")
    phone: Optional[str] = Field(None, max_length=50, description="Lead phone number")
    name: Optional[str] = Field(None, max_length=255, description="Lead name")
    source: Optional[str] = Field(None, max_length=100, description="Lead source")
    consent_given: bool = Field(default=False, description="GDPR consent status")
    # Scoring inputs
    budget_min: Optional[float] = Field(None, ge=0)
    budget_max: Optional[float] = Field(None, ge=0)
    target_price_min: Optional[float] = Field(None, ge=0)
    target_price_max: Optional[float] = Field(None, ge=0)
    desired_move_date: Optional[str] = Field(None, max_length=100)
    agent_id: Optional[str] = Field(None, max_length=36)
    property_id: Optional[str] = Field(None, max_length=255)


class LeadWithPriorityScoreResponse(LeadResponse):
    """Lead response with prioritized score breakdown."""

    priority_score: Optional[PrioritizedScoreResponse] = None


class AgentFunnelResponse(BaseModel):
    """Schema for agent lead funnel visualization."""

    agent_id: str
    total_leads: int
    by_priority: dict[str, int] = Field(
        default_factory=lambda: {"hot": 0, "warm": 0, "cool": 0, "cold": 0},
        description="Lead counts by priority tier",
    )
    by_status: dict[str, int] = Field(
        default_factory=lambda: {
            "new": 0,
            "contacted": 0,
            "qualified": 0,
            "converted": 0,
            "lost": 0,
        },
        description="Lead counts by status",
    )
    average_score: float = Field(0.0, description="Average lead score")
