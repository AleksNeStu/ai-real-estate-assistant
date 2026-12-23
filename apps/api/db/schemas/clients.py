"""The clients of an agent, and the list of what waits for them today."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal, Optional

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from core.text import clean

from .agents import UtcDatetime

ClientStatus = Literal["open", "won", "lost"]

ClientName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
StepText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


def _still_ahead(day: date) -> date:
    """A next step in the past is no next step. Somewhere it is still yesterday."""
    today = datetime.now(UTC).date()
    if not today - timedelta(days=1) <= day <= today + timedelta(days=3660):
        raise ValueError("The day of the next step has to be ahead")
    return day


CalendarDay = Annotated[date, Field(ge=date(2020, 1, 1), le=date(2100, 1, 1))]
StepDay = Annotated[date, AfterValidator(_still_ahead)]


class NextStep(BaseModel):
    """What happens next and on which day, or how it ended. One of them, always."""

    model_config = ConfigDict(extra="forbid")

    status: ClientStatus = "open"
    next_step: Optional[StepText] = None
    next_on: Optional[StepDay] = None

    @model_validator(mode="after")
    def _open_has_a_step(self) -> "NextStep":
        if self.status != "open":
            self.next_step = self.next_on = None
        elif self.next_step is None or self.next_on is None:
            raise ValueError("An open client needs a next step and its day")
        return self


class ClientContact(BaseModel):
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)

    @field_validator("email", "phone", mode="before")
    @classmethod
    def _says_something(cls, value: Any) -> Any:
        """A blank is nothing said."""
        return (clean(value) or None) if isinstance(value, str) else value


class ClientCreate(NextStep, ClientContact):
    name: ClientName
    note: Optional[NoteText] = None


class ClientUpdate(ClientContact):
    """A correction of who it is. What happens next has a request of its own."""

    model_config = ConfigDict(extra="forbid")

    name: Optional[ClientName] = None

    @field_validator("name")
    @classmethod
    def _has_a_name(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("A client has a name")
        return value


class ClientAnswer(NextStep):
    """The messages were answered. An answer that leaves nothing planned is refused."""

    text: Optional[NoteText] = Field(None, description="What was written. It is kept on the card")


class ClientNoteCreate(BaseModel):
    text: NoteText


class ClientNoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: Literal["note", "answer"]
    text: str
    created_at: UtcDatetime


class ClientEnquiry(BaseModel):
    """A message the client sent through the page of the agent."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str = Field(..., description="As the sender wrote it")
    message: str
    property_id: Optional[str] = None
    status: str
    created_at: UtcDatetime


class ClientViewing(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    property_id: str
    status: str
    proposed_datetime: UtcDatetime
    confirmed_datetime: Optional[UtcDatetime] = None
    notes: Optional[str] = None


class ClientSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    status: ClientStatus
    next_step: Optional[str] = Field(None, description="Null while nobody has decided it")
    next_on: Optional[date] = None
    created_at: UtcDatetime


class ClientResponse(ClientSummary):
    """The card."""

    notes: list[ClientNoteResponse]
    enquiries: list[ClientEnquiry]
    viewings: list[ClientViewing]


class ClientListResponse(BaseModel):
    items: list[ClientSummary]
    total: int


class TodayReason(BaseModel):
    """Why a client is on the list. The one thing it names is filled in."""

    kind: Literal["enquiry", "viewing_request", "viewing", "step"]
    enquiry: Optional[ClientEnquiry] = None
    viewing: Optional[ClientViewing] = None
    days_late: int = Field(0, description="Of a step: how long ago it was due")


class TodayItem(BaseModel):
    client: ClientSummary
    reasons: list[TodayReason]


class TodayResponse(BaseModel):
    day: date
    items: list[TodayItem]
    open_clients: int
    next_on: Optional[date] = Field(None, description="The first day after this one with a step")
