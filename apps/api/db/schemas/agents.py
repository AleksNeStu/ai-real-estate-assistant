"""Agent performance analytics and agent/broker system schemas."""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import AfterValidator, BaseModel, EmailStr, Field


def _in_utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC) if moment.tzinfo else moment.replace(tzinfo=UTC)


# SQLite keeps the clock and drops the zone, so a moment goes in as UTC and is
# labelled UTC when it comes back. A moment without a zone is read as UTC.
UtcDatetime = Annotated[datetime, AfterValidator(_in_utc)]

# =============================================================================
# Agent Performance Analytics Schemas (Task #56)
# =============================================================================

# Type literals
DealStatusType = Literal[
    "offer_submitted", "offer_accepted", "contract_signed", "closed", "fell_through"
]
DealTypeType = Literal["sale", "rent"]
CommissionStatusType = Literal["pending", "approved", "paid", "clawed_back"]
CommissionTypeType = Literal["primary", "split", "referral"]
GoalTypeType = Literal["leads", "deals", "revenue", "gci"]
PeriodTypeType = Literal["daily", "weekly", "monthly", "quarterly", "yearly"]


# Deal Schemas
class DealCreate(BaseModel):
    """Schema for creating a deal."""

    lead_id: str
    property_id: Optional[str] = None
    deal_type: DealTypeType
    deal_value: float = Field(..., ge=0)
    property_type: Optional[str] = None
    property_city: Optional[str] = None
    property_district: Optional[str] = None
    notes: Optional[str] = None


class DealUpdate(BaseModel):
    """Schema for updating a deal."""

    status: Optional[DealStatusType] = None
    deal_value: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None
    offer_accepted_at: Optional[datetime] = None
    contract_signed_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


class DealResponse(BaseModel):
    """Schema for deal response."""

    id: str
    lead_id: str
    agent_id: str
    property_id: Optional[str] = None
    deal_type: str
    deal_value: float
    currency: str
    status: str
    property_type: Optional[str] = None
    property_city: Optional[str] = None
    property_district: Optional[str] = None
    offer_submitted_at: datetime
    offer_accepted_at: Optional[datetime] = None
    contract_signed_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    days_to_close: Optional[int] = None  # Calculated field
    created_at: datetime

    model_config = {"from_attributes": True}


class DealListResponse(BaseModel):
    """Schema for paginated list of deals."""

    items: list[DealResponse]
    total: int
    page: int
    page_size: int


# Commission Schemas
class CommissionCreate(BaseModel):
    """Schema for creating a commission."""

    agent_id: str
    commission_type: CommissionTypeType = "primary"
    commission_rate: float = Field(..., ge=0, le=1)  # 0-1 range (e.g., 0.03 for 3%)
    notes: Optional[str] = None


class CommissionResponse(BaseModel):
    """Schema for commission response."""

    id: str
    deal_id: str
    # The agent link is dropped when the agent's account goes, so it can be null.
    agent_id: Optional[str] = None
    commission_type: str
    commission_rate: float
    commission_amount: float
    status: str
    paid_at: Optional[datetime] = None
    payment_reference: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# Agent Metrics Schemas
class AgentMetricsResponse(BaseModel):
    """Schema for agent performance metrics."""

    # Lead metrics
    total_leads: int
    active_leads: int
    new_leads_week: int
    high_value_leads: int  # Score >= 70

    # Deal metrics
    total_deals: int
    active_deals: int
    closed_deals: int
    fell_through_deals: int

    # Conversion metrics
    lead_to_qualified_rate: float  # percentage 0-100
    qualified_to_deal_rate: float
    overall_conversion_rate: float

    # Time metrics
    avg_time_to_first_contact_hours: Optional[float] = None
    avg_time_to_qualify_days: Optional[float] = None
    avg_time_to_close_days: Optional[float] = None

    # Financial metrics
    total_deal_value: float
    avg_deal_value: float
    total_commission: float
    pending_commission: float

    # Strengths analysis
    top_property_types: list[dict[str, Any]]
    top_locations: list[dict[str, Any]]
    avg_lead_score: float

    # Period comparison
    deals_change_percent: Optional[float] = None
    revenue_change_percent: Optional[float] = None


class TeamComparisonResponse(BaseModel):
    """Schema for team comparison data."""

    agent_id: str
    agent_name: str

    # Rank in team
    rank_by_deals: int
    rank_by_revenue: int
    rank_by_conversion: int
    total_agents: int

    # Comparison to average (percentage difference)
    deals_vs_avg_percent: float  # e.g., +15.5 means 15.5% above average
    revenue_vs_avg_percent: float
    conversion_vs_avg_percent: float
    time_to_close_vs_avg_percent: float

    # Team averages
    team_avg_deals: float
    team_avg_revenue: float
    team_avg_conversion: float
    team_avg_time_to_close_days: float


class PerformanceTrendPoint(BaseModel):
    """Schema for a single performance trend data point."""

    period: str  # "2024-01", "2024-W05", etc.
    period_start: datetime
    period_end: datetime
    leads: int
    deals_closed: int
    revenue: float
    conversion_rate: float
    avg_deal_value: float


class PerformanceTrendsResponse(BaseModel):
    """Schema for performance trends over time."""

    trends: list[PerformanceTrendPoint]
    interval: str  # day, week, month, quarter


class CoachingInsightResponse(BaseModel):
    """Schema for a coaching insight."""

    category: str  # strength, improvement, opportunity
    title: str
    description: str
    actionable_recommendation: str
    priority: int  # 1-5, 1 being highest


class CoachingInsightsResponse(BaseModel):
    """Schema for coaching insights."""

    insights: list[CoachingInsightResponse]


class GoalProgressResponse(BaseModel):
    """Schema for a single goal progress."""

    id: str
    goal_type: str
    target_value: float
    current_value: float
    progress_percent: float
    period_type: str
    period_start: datetime
    period_end: datetime
    is_achieved: bool
    days_remaining: int

    model_config = {"from_attributes": True}


class GoalProgressListResponse(BaseModel):
    """Schema for goal progress list."""

    goals: list[GoalProgressResponse]


class TopPerformerEntry(BaseModel):
    """Schema for a top performer entry."""

    agent_id: str
    agent_name: str
    agent_email: Optional[str] = None
    metric_value: float
    rank: int


class TopPerformersResponse(BaseModel):
    """Schema for top performers list."""

    performers: list[TopPerformerEntry]
    metric: str  # deals, revenue, conversion
    period_days: int


class AgentNeedingSupport(BaseModel):
    """Schema for an agent flagged as needing support."""

    agent_id: str
    agent_name: str
    agent_email: Optional[str] = None
    days_without_deal: int
    total_leads: int
    conversion_rate: float
    last_deal_at: Optional[datetime] = None
    suggested_actions: list[str]


class AgentsNeedingSupportResponse(BaseModel):
    """Schema for agents needing support list."""

    agents: list[AgentNeedingSupport]
    threshold_days: int


# Goal Management Schemas
class AgentGoalCreate(BaseModel):
    """Schema for creating an agent goal."""

    goal_type: GoalTypeType
    target_value: float = Field(..., gt=0)
    period_type: PeriodTypeType
    period_start: datetime
    period_end: datetime


class AgentGoalUpdate(BaseModel):
    """Schema for updating an agent goal."""

    target_value: Optional[float] = Field(None, gt=0)
    current_value: Optional[float] = None
    is_active: Optional[bool] = None


# =============================================================================
# Agent/Broker System Schemas (Task #45)
# =============================================================================

# Type literals
InquiryStatusType = Literal["new", "read", "responded", "closed"]
InquiryTypeType = Literal["general", "property", "financing", "viewing"]
AppointmentStatusType = Literal["requested", "confirmed", "cancelled", "completed"]
ListingTypeType = Literal["sale", "rent", "both"]


# Agent Profile Schemas
class AgentProfileCreate(BaseModel):
    """Schema for creating an agent profile."""

    agency_name: Optional[str] = Field(None, max_length=255)
    agency_id: Optional[str] = Field(None, max_length=36)
    license_number: Optional[str] = Field(None, max_length=100)
    license_state: Optional[str] = Field(None, max_length=50)
    professional_email: Optional[EmailStr] = None
    professional_phone: Optional[str] = Field(None, max_length=50)
    office_address: Optional[str] = Field(None, max_length=500)
    specialties: Optional[list[str]] = None
    service_areas: Optional[list[str]] = None
    property_types: Optional[list[str]] = None
    languages: Optional[list[str]] = None
    bio: Optional[str] = Field(None, max_length=2000)
    profile_image_url: Optional[str] = Field(None, max_length=500)


class AgentProfileUpdate(BaseModel):
    """Schema for updating an agent profile."""

    agency_name: Optional[str] = Field(None, max_length=255)
    license_number: Optional[str] = Field(None, max_length=100)
    license_state: Optional[str] = Field(None, max_length=50)
    professional_email: Optional[EmailStr] = None
    professional_phone: Optional[str] = Field(None, max_length=50)
    office_address: Optional[str] = Field(None, max_length=500)
    specialties: Optional[list[str]] = None
    service_areas: Optional[list[str]] = None
    property_types: Optional[list[str]] = None
    languages: Optional[list[str]] = None
    bio: Optional[str] = Field(None, max_length=2000)
    profile_image_url: Optional[str] = Field(None, max_length=500)
    is_active: Optional[bool] = None


class AgentProfileResponse(BaseModel):
    """Schema for agent profile response."""

    id: str
    # None in a public payload: the account behind the profile is not public.
    user_id: Optional[str] = None
    # User info (joined)
    name: Optional[str] = None
    email: Optional[str] = None
    # Professional info
    agency_name: Optional[str] = None
    license_number: Optional[str] = None
    license_state: Optional[str] = None
    professional_email: Optional[str] = None
    professional_phone: Optional[str] = None
    office_address: Optional[str] = None
    # Specialization
    specialties: Optional[list[str]] = None
    service_areas: Optional[list[str]] = None
    property_types: Optional[list[str]] = None
    languages: Optional[list[str]] = None
    # Rating & Stats
    average_rating: float
    total_reviews: int
    total_sales: int
    total_rentals: int
    # The number of that agent's active listings in the catalogue. It is the
    # count the directory shows and the count the directory sorts by, so the
    # two can never disagree. None means the endpoint did not count them.
    listings_count: Optional[int] = None
    # Status
    is_verified: bool
    is_active: bool
    # Media
    profile_image_url: Optional[str] = None
    bio: Optional[str] = None
    # Timestamps
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AgentProfileListResponse(BaseModel):
    """Schema for paginated list of agent profiles."""

    items: list[AgentProfileResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AgentFilters(BaseModel):
    """Schema for filtering agents."""

    city: Optional[str] = Field(None, max_length=100)
    specialty: Optional[str] = Field(None, max_length=50)
    property_type: Optional[str] = Field(None, max_length=50)
    min_rating: Optional[float] = Field(None, ge=0, le=5)
    agency_id: Optional[str] = None
    is_verified: Optional[bool] = None
    language: Optional[str] = Field(None, max_length=10)
    sort_by: Literal["rating", "listings", "reviews", "created"] = "rating"
    sort_order: Literal["asc", "desc"] = "desc"


# Agent Listing Schemas
class AgentListingCreate(BaseModel):
    """Schema for creating an agent listing."""

    property_id: str = Field(..., max_length=255)
    listing_type: ListingTypeType = "sale"
    is_primary: bool = False
    commission_rate: Optional[float] = Field(None, ge=0, le=1)


class AgentListingResponse(BaseModel):
    """Schema for agent listing response."""

    id: str
    agent_id: str
    property_id: str
    listing_type: str
    is_primary: bool
    is_active: bool
    commission_rate: Optional[float] = None
    created_at: datetime
    # Optional property data (from ChromaDB)
    property: Optional[dict[str, Any]] = None

    model_config = {"from_attributes": True}


class AgentListingListResponse(BaseModel):
    """Schema for list of agent listings."""

    items: list[AgentListingResponse]
    total: int


# Agent Inquiry Schemas
class AgentInquiryCreate(BaseModel):
    """Schema for creating an agent inquiry (contact form)."""

    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=50)
    property_id: Optional[str] = Field(None, max_length=255)
    inquiry_type: InquiryTypeType = "general"
    message: str = Field(..., min_length=10, max_length=5000)


class AgentInquiryUpdate(BaseModel):
    """Schema for updating an inquiry (agent only)."""

    status: Optional[InquiryStatusType] = None
    notes: Optional[str] = Field(None, max_length=2000)


class AgentInquiryResponse(BaseModel):
    """Schema for agent inquiry response."""

    id: str
    agent_id: str
    # Inquirer info
    user_id: Optional[str] = None
    visitor_id: Optional[str] = None
    name: str
    email: str
    phone: Optional[str] = None
    # Inquiry details
    property_id: Optional[str] = None
    inquiry_type: str
    message: str
    # Status
    status: str
    # Timestamps
    created_at: UtcDatetime
    read_at: Optional[UtcDatetime] = None
    responded_at: Optional[UtcDatetime] = None
    # Optional property data
    property: Optional[dict[str, Any]] = None

    model_config = {"from_attributes": True}


class AgentInquiryListResponse(BaseModel):
    """Schema for paginated list of agent inquiries."""

    items: list[AgentInquiryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# Viewing Appointment Schemas
class ViewingAppointmentCreate(BaseModel):
    """Schema for creating a viewing appointment request."""

    property_id: str = Field(..., max_length=255)
    proposed_datetime: UtcDatetime
    duration_minutes: int = Field(default=60, ge=15, le=480)  # 15 min to 8 hours
    client_name: str = Field(..., min_length=1, max_length=255)
    client_email: EmailStr
    client_phone: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = Field(None, max_length=2000)


class ViewingAppointmentUpdate(BaseModel):
    """Schema for updating an appointment (agent only)."""

    status: Optional[AppointmentStatusType] = None
    confirmed_datetime: Optional[UtcDatetime] = None
    notes: Optional[str] = Field(None, max_length=2000)
    cancellation_reason: Optional[str] = Field(None, max_length=1000)


class ViewingAppointmentResponse(BaseModel):
    """Schema for viewing appointment response."""

    id: str
    agent_id: str
    # Client info
    user_id: Optional[str] = None
    visitor_id: Optional[str] = None
    client_name: str
    client_email: str
    client_phone: Optional[str] = None
    # Property
    property_id: str
    # Scheduling
    proposed_datetime: UtcDatetime
    confirmed_datetime: Optional[UtcDatetime] = None
    duration_minutes: int
    # Status
    status: str
    notes: Optional[str] = None
    cancellation_reason: Optional[str] = None
    # Timestamps
    created_at: UtcDatetime
    updated_at: UtcDatetime
    # Optional property data
    property: Optional[dict[str, Any]] = None
    # Optional agent info
    agent_name: Optional[str] = None

    model_config = {"from_attributes": True}


class ViewingAppointmentListResponse(BaseModel):
    """Schema for paginated list of viewing appointments."""

    items: list[ViewingAppointmentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
