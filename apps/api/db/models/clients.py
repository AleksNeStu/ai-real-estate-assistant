"""The clients of an agent, and what was said about them."""

from datetime import UTC, date, datetime
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.text import fold
from db.database import Base

from .agents import AgentInquiry, ViewingAppointment
from .workspace import Shortlist


class Client(Base):
    """Somebody an agent works for, kept to that agent.

    An open client has a day on which something happens next, and the database
    refuses one without it. A `Lead` is the other thing - a visitor of the site,
    found by a cookie and given a score.
    """

    __tablename__ = "clients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # open, won or lost
    status: Mapped[str] = mapped_column(String(10), default="open", nullable=False)
    # What the agent said they would do. Empty when a message came in and nobody
    # has decided yet: the day is there, the decision is not.
    next_step: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    next_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # When the agent last said it. What the client likes after that is news.
    planned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # What they look for: `ClientWants`. Empty until the agent asks them.
    wants: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON(none_as_null=True), nullable=True)

    # What a search reads: the name, the address and the number without case and accents.
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    notes: Mapped[list["ClientNote"]] = relationship(
        "ClientNote",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ClientNote.created_at.desc()",
    )
    enquiries: Mapped[list[AgentInquiry]] = relationship(
        AgentInquiry, passive_deletes=True, order_by=AgentInquiry.created_at.desc()
    )
    viewings: Mapped[list[ViewingAppointment]] = relationship(
        ViewingAppointment,
        passive_deletes=True,
        order_by=ViewingAppointment.proposed_datetime.desc(),
    )

    shortlists: Mapped[list[Shortlist]] = relationship(
        Shortlist, passive_deletes=True, order_by=Shortlist.created_at.desc()
    )

    __table_args__ = (
        CheckConstraint("status <> 'open' OR next_on IS NOT NULL", name="open_has_a_day"),
        Index("ix_clients_user_next", "user_id", "status", "next_on"),
    )


@event.listens_for(Client, "before_insert")
@event.listens_for(Client, "before_update")
def _keep_the_words(_mapper: Any, _connection: Any, row: Client) -> None:
    digits = "".join(ch for ch in row.phone or "" if ch.isdigit())
    row.search_text = "\n".join((fold(row.name), fold(row.email or ""), digits))


class ClientNote(Base):
    """A line of the history of a client: a note, or the answer that was sent."""

    __tablename__ = "client_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    # The agent. An account's data is found by this column.
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # note or answer
    kind: Mapped[str] = mapped_column(String(10), default="note", nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
