"""Comparison, price, location, legal, CRM and investment models."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ComparePropertiesRequest(BaseModel):
    property_ids: List[str]


class ComparedProperty(BaseModel):
    id: Optional[str] = None
    price: Optional[float] = None
    price_per_sqm: Optional[float] = None
    city: Optional[str] = None
    rooms: Optional[float] = None
    bathrooms: Optional[float] = None
    area_sqm: Optional[float] = None
    year_built: Optional[int] = None
    property_type: Optional[str] = None


class CompareSummary(BaseModel):
    count: int
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    price_difference: Optional[float] = None


class ComparePropertiesResponse(BaseModel):
    properties: List[ComparedProperty]
    summary: CompareSummary


class PriceAnalysisRequest(BaseModel):
    query: str


class PriceAnalysisResponse(BaseModel):
    query: str
    count: int
    average_price: Optional[float] = None
    median_price: Optional[float] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    average_price_per_sqm: Optional[float] = None
    median_price_per_sqm: Optional[float] = None
    distribution_by_type: Dict[str, int] = {}


class LocationAnalysisRequest(BaseModel):
    property_id: str


class LocationAnalysisResponse(BaseModel):
    property_id: str
    city: Optional[str] = None
    neighborhood: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None


class LegalCheckRequest(BaseModel):
    text: str


class LegalCheckResponse(BaseModel):
    risks: List[Dict[str, Any]] = []
    score: float = 0.0


class DataEnrichmentRequest(BaseModel):
    address: str


class DataEnrichmentResponse(BaseModel):
    address: str
    data: Dict[str, Any] = {}


class CRMContactRequest(BaseModel):
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None


class CRMContactResponse(BaseModel):
    id: str


# Investment Analysis Models for TASK-019
class InvestmentAnalysisRequest(BaseModel):
    """Request model for investment property analysis."""

    property_price: float = Field(..., gt=0, description="Purchase price of the property")
    monthly_rent: float = Field(..., gt=0, description="Expected monthly rental income")
    down_payment_percent: float = Field(
        default=20.0, ge=0, le=100, description="Down payment percentage"
    )
    closing_costs: float = Field(default=0.0, ge=0, description="Closing costs (one-time)")
    renovation_costs: float = Field(default=0.0, ge=0, description="Renovation costs (one-time)")
    interest_rate: float = Field(
        default=4.5, ge=0, le=100, description="Annual interest rate percentage"
    )
    loan_years: int = Field(default=30, gt=0, le=50, description="Loan term in years")
    property_tax_monthly: float = Field(default=0.0, ge=0, description="Monthly property tax")
    insurance_monthly: float = Field(default=0.0, ge=0, description="Monthly insurance")
    hoa_monthly: float = Field(default=0.0, ge=0, description="Monthly HOA fees")
    maintenance_percent: float = Field(
        default=1.0, ge=0, description="Annual maintenance percentage of property value"
    )
    vacancy_rate: float = Field(default=5.0, ge=0, le=100, description="Vacancy rate percentage")
    management_percent: float = Field(
        default=0.0, ge=0, description="Property management fee percentage of rent"
    )


class InvestmentAnalysisResponse(BaseModel):
    """Response model for investment property analysis."""

    monthly_cash_flow: float
    annual_cash_flow: float
    cash_on_cash_roi: float
    cap_rate: float
    gross_yield: float
    net_yield: float
    total_investment: float
    monthly_income: float
    monthly_expenses: float
    annual_income: float
    annual_expenses: float
    monthly_mortgage: float
    investment_score: float
    score_breakdown: Dict[str, float]


class CompareInvestmentsRequest(BaseModel):
    """Request model for comparing investment properties."""

    property_ids: List[str]


class ComparedInvestmentProperty(BaseModel):
    """Investment comparison data for a single property."""

    property_id: Optional[str] = None
    price: Optional[float] = None
    monthly_rent: Optional[float] = None
    monthly_cash_flow: Optional[float] = None
    cash_on_cash_roi: Optional[float] = None
    cap_rate: Optional[float] = None
    investment_score: Optional[float] = None


class CompareInvestmentsResponse(BaseModel):
    """Response model for investment property comparison."""

    properties: List[ComparedInvestmentProperty]
    summary: Dict[str, Any] = Field(default_factory=dict)


class NegotiationRequest(BaseModel):
    """Request model for negotiation analysis."""

    property_identifier: str = Field(
        ...,
        min_length=1,
        description="Property ID or address to analyse",
    )
    user_budget: Optional[float] = Field(
        default=None,
        gt=0,
        description="Buyer's maximum budget",
    )
    tone: str = Field(
        default="formal",
        description="Tone for outreach template: formal, friendly, or assertive",
    )


class NegotiationPriceBand(BaseModel):
    """Suggested price band."""

    lower: Optional[float] = None
    mid: Optional[float] = None
    upper: Optional[float] = None
    user_budget: Optional[float] = None


class NegotiationPropertyInfo(BaseModel):
    """Summary of the analysed property."""

    id: Optional[str] = None
    city: Optional[str] = None
    property_type: Optional[str] = None
    rooms: Optional[Any] = None
    area_sqm: Optional[float] = None
    asking_price: Optional[float] = None


class NegotiationResponse(BaseModel):
    """Response model for negotiation analysis."""

    property: NegotiationPropertyInfo
    price_band: NegotiationPriceBand
    opening_offer: Optional[float] = None
    arguments: List[str] = []
    email_template: Optional[str] = None
    disclaimer: str
