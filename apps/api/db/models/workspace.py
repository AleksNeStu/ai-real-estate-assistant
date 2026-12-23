"""What an agent works with: their own properties, and the shortlists they send."""

from datetime import UTC, datetime
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.text import fold
from db.database import Base


def _id() -> Mapped[str]:
    return mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))


def _belongs_to(target: str) -> Mapped[str]:
    return mapped_column(
        String(36), ForeignKey(target, ondelete="CASCADE"), nullable=False, index=True
    )


def _now(**options: Any) -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False, **options
    )


class AgentProperty(Base):
    """A property an agent offers, kept to themselves.

    It is not in the catalogue: neither the search nor the assistant sees it. An
    `AgentListing` is the other thing - a line of a public profile that points at
    a property of the catalogue.
    """

    __tablename__ = "agent_properties"

    id: Mapped[str] = _id()
    user_id: Mapped[str] = _belongs_to("users.id")

    # The agent's own number for it, and what tells an imported row apart from
    # the ones that are already here. It outlives every later correction.
    reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    source_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    title: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    district: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    property_type: Mapped[str] = mapped_column(String(20), default="apartment", nullable=False)
    listing_type: Mapped[str] = mapped_column(String(20), default="sale", nullable=False)
    price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rooms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # The rest of what was stated: the floor, the year, the amenities. A fact
    # nobody stated is not here at all.
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    # What a search reads: the words of the listing without case and accents.
    # SQLite lowers the letters of English only, so it is not left to the database.
    search_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = _now(onupdate=lambda: datetime.now(UTC))

    # What there is to see, without the pictures themselves. The first is the cover.
    photos: Mapped[list["AgentPropertyPhoto"]] = relationship(
        "AgentPropertyPhoto",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AgentPropertyPhoto.position, AgentPropertyPhoto.created_at",
        lazy="selectin",
    )

    __table_args__ = (Index("uq_agent_properties_source", "user_id", "source_key", unique=True),)


SEARCHED = ("title", "address", "city", "district", "reference")


@event.listens_for(AgentProperty, "before_insert")
@event.listens_for(AgentProperty, "before_update")
def _keep_the_words(_mapper: Any, _connection: Any, row: AgentProperty) -> None:
    row.search_text = "\n".join(fold(getattr(row, name) or "") for name in SEARCHED)


def _picture() -> Mapped[bytes]:
    """Read by the one route that serves it. In a list it would be a hundred megabytes."""
    return mapped_column(LargeBinary, nullable=False, deferred=True, deferred_raiseload=True)


class AgentPropertyPhoto(Base):
    """A photo or a floor plan of an agent's property.

    It is kept with the property and not in a folder: one backup has both, and what
    deletes the one deletes the other. It names no account, because it goes where
    the property goes.
    """

    __tablename__ = "agent_property_photos"

    id: Mapped[str] = _id()
    property_id: Mapped[str] = _belongs_to("agent_properties.id")
    kind: Mapped[str] = mapped_column(String(10), default="photo", nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Of the large picture, so a page can leave room for it.
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    # The bytes of both.
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    large: Mapped[bytes] = _picture()
    small: Mapped[bytes] = _picture()
    created_at: Mapped[datetime] = _now()


class Shortlist(Base):
    """The properties an agent picked for one client, behind one link."""

    __tablename__ = "shortlists"

    id: Mapped[str] = _id()
    user_id: Mapped[str] = _belongs_to("users.id")
    # The client it was made for. It goes with their card.
    client_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=True, index=True
    )
    # Who it is for, in the agent's words. The client never sees it.
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # The secret in the link. Empty until the agent asks for one, and again when
    # they take it back.
    share_token: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, unique=True, index=True
    )
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = _now(onupdate=lambda: datetime.now(UTC))

    items: Mapped[list["ShortlistItem"]] = relationship(
        "ShortlistItem",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ShortlistItem.position",
    )


class ShortlistItem(Base):
    """One property of a shortlist, and what the client said about it."""

    __tablename__ = "shortlist_items"

    id: Mapped[str] = _id()
    # The owner of the shortlist. An account's data is found by this column.
    user_id: Mapped[str] = _belongs_to("users.id")
    shortlist_id: Mapped[str] = _belongs_to("shortlists.id")
    property_id: Mapped[str] = _belongs_to("agent_properties.id")
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # "liked", or nothing yet.
    reaction: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    reacted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _now()

    property: Mapped[AgentProperty] = relationship(AgentProperty)

    __table_args__ = (
        Index("uq_shortlist_items_property", "shortlist_id", "property_id", unique=True),
    )
