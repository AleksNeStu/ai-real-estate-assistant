"""An agent's own properties, and the shortlists they send."""

from datetime import datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from data.schemas import ListingType, PropertyType

CurrencyType = Literal["PLN", "EUR", "USD", "GBP", "CZK", "UAH"]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class PropertyFacts(BaseModel):
    """What can be said about a property. A fact nobody stated is null, not false."""

    title: Optional[str] = Field(None, max_length=300)
    description: Optional[str] = Field(None, max_length=5000)
    city: Optional[str] = Field(None, max_length=120)
    district: Optional[str] = Field(None, max_length=120)
    property_type: Optional[PropertyType] = None
    listing_type: Optional[ListingType] = None
    price: Optional[float] = Field(None, ge=0, le=10_000_000_000)
    currency: Optional[CurrencyType] = None
    area_sqm: Optional[float] = Field(None, gt=0, le=1_000_000)
    rooms: Optional[float] = Field(None, ge=0, le=50)
    floor: Optional[float] = Field(None, ge=-5, le=200)
    total_floors: Optional[float] = Field(None, ge=0, le=200)
    year_built: Optional[int] = Field(None, ge=1000, le=2100)
    has_parking: Optional[bool] = None
    has_garden: Optional[bool] = None
    has_garage: Optional[bool] = None
    is_furnished: Optional[bool] = None
    has_balcony: Optional[bool] = None
    has_elevator: Optional[bool] = None


class AgentPropertyUpdate(PropertyFacts):
    """A correction. It changes the facts it names and leaves the others alone."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    address: Optional[str] = Field(None, max_length=300)

    @field_validator("city", "property_type", "listing_type")
    @classmethod
    def _stays_stated(cls, value: Any) -> Any:
        """Every property is somewhere, is something, and is for sale or for rent."""
        if not value:
            raise ValueError("cannot be empty")
        return value


class AgentPropertyResponse(PropertyFacts):
    """A property as its agent sees it."""

    id: str
    reference: Optional[str] = None
    address: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AgentPropertyListResponse(BaseModel):
    items: list[AgentPropertyResponse]
    total: int


class SheetRowError(BaseModel):
    """A row that did not come in. `row` is the number the sheet shows."""

    row: int
    field: str
    reason: str


class SheetImportResponse(BaseModel):
    """What a sheet brought, and everything it did not."""

    imported: int
    already_there: int
    errors: list[SheetRowError]
    ignored_columns: list[str]


class ShortlistCreate(BaseModel):
    name: Name = Field(..., description="Who it is for. The client never sees it.")
    property_ids: list[str] = Field(..., min_length=1, max_length=50)


class ShortlistItemResponse(BaseModel):
    """One property of a shortlist, for the agent."""

    id: str
    liked: bool
    reacted_at: Optional[datetime] = None
    property: AgentPropertyResponse


class ShortlistResponse(BaseModel):
    id: str
    name: str
    share_token: Optional[str] = Field(None, description="Set while the shortlist has a link")
    items: list[ShortlistItemResponse]
    created_at: datetime


class ShortlistSummary(BaseModel):
    """A line of the agent's list."""

    id: str
    name: str
    shared: bool
    property_count: int
    liked_count: int
    created_at: datetime


class ShortlistListResponse(BaseModel):
    items: list[ShortlistSummary]
    total: int


class ShortlistShareResponse(BaseModel):
    """The secret part of a shortlist's link."""

    share_token: str


class SharedShortlistItem(PropertyFacts):
    """One property, for whoever was given the link.

    The street, the agent's own number and the id of the property are left out:
    the reader is a client who has not signed anything yet.
    """

    id: str = Field(..., description="The line of this shortlist, not the property")
    liked: bool


class SharedShortlistResponse(BaseModel):
    items: list[SharedShortlistItem]


class Reaction(BaseModel):
    liked: bool
