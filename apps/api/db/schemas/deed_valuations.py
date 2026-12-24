"""A valuation from registered deeds, for its agent and for whoever has its link."""

from datetime import date
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from core.text import clean

from .agents import UtcDatetime

Market = Literal["secondary", "primary", "any"]
ReportLanguage = Literal["pl", "en"]
Words = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


class DeedValuationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    street: Words = ""
    number: Annotated[str, StringConstraints(strip_whitespace=True, max_length=16)] = ""
    area_sqm: float = Field(..., ge=10, le=500)
    market: Market = Field("secondary", description="`primary` is what developers sold")
    county: Optional[Annotated[str, StringConstraints(pattern=r"^\d{4}$")]] = Field(
        None, description="Which of the towns of this name, by the TERYT code of its county"
    )


class LeftOut(BaseModel):
    """A deed is never left out in silence: the reason goes into the report."""

    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class DeedResponse(BaseModel):
    id: str
    address: str
    sold_on: date
    area_sqm: float
    price: float
    price_per_sqm: float
    market: Optional[Literal["secondary", "primary"]] = None
    rooms: Optional[int] = None
    floor: Optional[int] = None
    distance: Optional[int] = Field(None, description="Metres in a straight line, when known")
    reference: str = Field("", description="The number of the deed in the register")
    used: bool = Field(..., description="The estimate stands on it")
    left_out: Optional[str] = Field(None, description="Why the agent left it out")


class Accuracy(BaseModel):
    """How far such estimates were from the prices that were paid."""

    tested: int = Field(..., description="Sales that were valued as if they had not happened yet")
    answered: float = Field(..., description="The part of them that had enough deeds")
    median_error: float = Field(..., description="Half of the estimates were closer than this")
    within_10: float
    within_20: float
    in_range: float = Field(..., description="How often the price was inside the range")


class CountyAccuracy(Accuracy):
    county: str = Field(..., description="The first four digits of the TERYT code")


class AccuracyResponse(BaseModel):
    measured_on: date
    everywhere: Accuracy
    counties: list[CountyAccuracy]


class DeedValuationSummary(BaseModel):
    id: str
    city: str
    street: str
    number: str
    area_sqm: float
    market: Market
    valued_on: date
    estimate: Optional[float] = Field(None, description="Null: there are not enough deeds")
    shared: bool
    created_at: UtcDatetime


class ValuationFigures(BaseModel):
    """What the deeds say. All of it can be computed again from the ones that are `used`."""

    city: str
    street: str
    number: str
    area_sqm: float
    market: Market
    valued_on: date
    located: bool
    estimate: Optional[float] = None
    low: Optional[float] = None
    high: Optional[float] = None
    price_per_sqm: Optional[float] = Field(None, description="The middle one of the used deeds")
    used_count: int
    enough: int = Field(..., description="With fewer deeds there is no estimate")
    first_day: Optional[date] = None
    last_day: Optional[date] = None
    farthest: Optional[int] = None
    deeds: list[DeedResponse]
    accuracy: Optional[Accuracy] = Field(None, description="Of the county of the flat")
    county_name: Optional[str] = Field(None, description="Nothing for a city that is a county")
    voivodeship: Optional[str] = None


class DeedValuationResponse(ValuationFigures):
    id: str
    share_token: Optional[str] = None
    created_at: UtcDatetime


class DeedValuationListResponse(BaseModel):
    items: list[DeedValuationSummary]
    total: int


class BrandUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: Optional[str] = Field(None, max_length=200)
    person: Optional[str] = Field(None, max_length=200)
    phone: Optional[str] = Field(None, max_length=50)
    email: Optional[EmailStr] = None

    @field_validator("*", mode="before")
    @classmethod
    def _says_something(cls, value: Any) -> Any:
        """A blank is nothing said."""
        return (clean(value) or None) if isinstance(value, str) else value


class BrandResponse(BaseModel):
    company: Optional[str] = None
    person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    has_logo: bool = False


class SharedValuationResponse(ValuationFigures):
    """For whoever has the link: the same deeds and reasons, and who made it."""

    brand: BrandResponse


class CountyCoverage(BaseModel):
    code: str
    name: str
    voivodeship: str
    state: Literal["loaded", "no_town", "not_loaded"] = Field(
        ..., description="`no_town`: the county publishes its sales without saying which town"
    )


class CoverageResponse(BaseModel):
    counties: list[CountyCoverage]
