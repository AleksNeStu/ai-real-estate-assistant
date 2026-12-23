"""An agent's own properties, and the shortlists they send."""

from datetime import date, datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from core.text import clean
from data.agent_sheet import FIRST_DAY, LIMITS, LONGEST, last_day
from data.schemas import ListingType, PropertyType
from data.shown_place import LocationPrecision

EnergyClass = Literal["A+", "A", "B", "C", "D", "E", "F", "G"]
CurrencyType = Literal["PLN", "EUR", "USD", "GBP", "CZK", "UAH"]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def _number(name: str, description: Optional[str] = None) -> Any:
    """Within what a sheet may say as well: what goes out in one comes back."""
    low, high = LIMITS[name]
    return Field(None, ge=low, le=high, description=description)


def _text(name: str, description: Optional[str] = None) -> Any:
    return Field(None, max_length=LONGEST[name], description=description)


class PropertyFacts(BaseModel):
    """What can be said about a property. A fact nobody stated is null, not false."""

    title: Optional[str] = _text("title")
    description: Optional[str] = _text("description")
    city: Optional[str] = _text("city")
    district: Optional[str] = _text("district")
    property_type: Optional[PropertyType] = None
    listing_type: Optional[ListingType] = None
    price: Optional[float] = _number("price")
    currency: Optional[CurrencyType] = None
    area_sqm: Optional[float] = _number("area_sqm")
    rooms: Optional[float] = _number("rooms")
    floor: Optional[float] = _number("floor")
    total_floors: Optional[float] = _number("total_floors")
    year_built: Optional[int] = _number("year_built")
    has_parking: Optional[bool] = None
    has_garden: Optional[bool] = None
    has_garage: Optional[bool] = None
    is_furnished: Optional[bool] = None
    has_balcony: Optional[bool] = None
    has_elevator: Optional[bool] = None
    monthly_costs: Optional[float] = _number(
        "monthly_costs", "What whoever lives there pays every month on top of the price or the rent"
    )
    energy_rating: Optional[EnergyClass] = None
    confirmed_on: Optional[date] = Field(
        None, description="The day the agent last checked that all of this is still true"
    )


class AgentPropertyUpdate(PropertyFacts):
    """A correction. It changes the facts it names and leaves the others alone."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reference: Optional[str] = _text("reference", "The agent's own number")
    address: Optional[str] = _text("address")
    location_precision: Optional[LocationPrecision] = Field(
        None, description="How much of the address a client is told. Nothing said: the district"
    )

    @field_validator(
        "title", "description", "city", "district", "address", "reference", mode="before"
    )
    @classmethod
    def _says_something(cls, value: Any) -> Any:
        """A blank is nothing said."""
        return (clean(value) or None) if isinstance(value, str) else value

    @field_validator("city", "property_type", "listing_type")
    @classmethod
    def _stays_stated(cls, value: Any) -> Any:
        """Every property is somewhere, is something, and is for sale or for rent."""
        if not value:
            raise ValueError("cannot be empty")
        return value

    @field_validator("confirmed_on")
    @classmethod
    def _was_a_day(cls, value: Optional[date]) -> Optional[date]:
        if value and not FIRST_DAY <= value <= last_day():
            raise ValueError("is not a day this could have been confirmed on")
        return value


class AgentPropertyCreate(AgentPropertyUpdate):
    """A property written by hand. What is not said about it stays unsaid."""

    city: str = Field(..., max_length=LONGEST["city"])
    property_type: PropertyType
    listing_type: ListingType


PhotoKind = Literal["photo", "plan"]
PhotoSize = Literal["small", "large"]


class PhotoResponse(BaseModel):
    """A photo or a floor plan. The picture has an address of its own."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: PhotoKind
    width: int = Field(..., description="Of the large picture")
    height: int


class PhotoOrder(BaseModel):
    ids: list[str] = Field(..., max_length=100, description="Every photo there is, once")


class AgentPropertyResponse(PropertyFacts):
    """A property as its agent sees it."""

    id: str
    photos: list[PhotoResponse] = Field(..., description="The first is the cover")
    reference: Optional[str] = None
    address: Optional[str] = None
    location_precision: Optional[LocationPrecision] = None
    created_at: datetime
    updated_at: datetime


MAX_PROPERTIES = 2000


class ListingQuery(BaseModel):
    """What somebody looks for among the properties of agents.

    A property that does not state a fact is not found by it: without a price it is
    under no price.
    """

    # A filter with a typing error would be a search without that filter.
    model_config = ConfigDict(extra="forbid")

    q: Optional[str] = Field(
        None, max_length=100, description="Words of the title, the place or the number, all of them"
    )
    listing_type: Optional[ListingType] = None
    property_type: Optional[PropertyType] = None
    city: Optional[str] = Field(None, max_length=120, description="In any spelling")
    min_price: Optional[float] = Field(None, ge=0)
    max_price: Optional[float] = Field(None, ge=0)
    currency: CurrencyType = Field("PLN", description="The currency of the two prices")
    min_area: Optional[float] = Field(None, ge=0)
    max_area: Optional[float] = Field(None, ge=0)
    min_rooms: Optional[float] = Field(None, ge=0)
    max_rooms: Optional[float] = Field(None, ge=0)
    energy_rating: Optional[EnergyClass] = None
    has_photos: Optional[bool] = None
    limit: int = Field(50, ge=1, le=100)
    offset: int = Field(0, ge=0, le=MAX_PROPERTIES)


class AgentPropertyListResponse(BaseModel):
    items: list[AgentPropertyResponse]
    total: int
    cities: list[str] = Field(..., description="Every city there is, whatever was searched for")


class SheetRowError(BaseModel):
    """A row that did not come in. `row` is the number the sheet shows."""

    row: int
    field: str
    reason: str


class SheetImportResponse(BaseModel):
    """What a sheet brought, and everything it did not."""

    imported: int
    updated: int = Field(..., description="Were here before and say what the sheet says now")
    already_there: int
    errors: list[SheetRowError]
    unclear: list[SheetRowError] = Field(
        ..., description="Cells that could not be read. Their rows came in without them"
    )
    ignored_columns: list[str]
    records: dict[str, str] = Field(
        ...,
        description="The record keys of the file, each with the id of the listing that was added"
        " for it. The photos of an archive are sent there",
    )


class SheetColumnResponse(BaseModel):
    """A column of the sheet, and the fact it is read as."""

    index: int
    header: str = Field(..., description="Its letter when the sheet does not name it")
    samples: list[str]
    field: Optional[str] = Field(None, description="Nothing: the column is left out")


class SheetPreviewResponse(BaseModel):
    """What an import of the sheet would do. While no column is the city, no row is read."""

    columns: list[SheetColumnResponse]
    rows: int
    new: int
    known: int
    changed: int = Field(..., description="How many of the known ones the sheet says else about")
    errors: list[SheetRowError]
    unclear: list[SheetRowError]


class ShortlistCreate(BaseModel):
    name: Name = Field(..., description="Who it is for. The client never sees it.")
    property_ids: list[str] = Field(
        ..., min_length=1, max_length=50, description="The agent's own, or those of colleagues"
    )
    client_id: Optional[str] = Field(None, description="The client it is made for")


class ShortlistItemResponse(BaseModel):
    """One property of a shortlist, for the agent."""

    id: str
    liked: bool
    reacted_at: Optional[datetime] = None
    property: AgentPropertyResponse


class ShortlistResponse(BaseModel):
    id: str
    name: str
    client_id: Optional[str] = None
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

    The agent's own number and the id of the property are left out, and so is the
    address, unless the agent says how much of it may be told: the reader is a
    client who has not signed anything yet.
    """

    id: str = Field(..., description="The line of this shortlist, not the property")
    liked: bool
    address: Optional[str] = Field(None, description="As much of it as the agent lets be told")
    photos: list[PhotoResponse]


class SharedShortlistResponse(BaseModel):
    items: list[SharedShortlistItem]


class Reaction(BaseModel):
    liked: bool
