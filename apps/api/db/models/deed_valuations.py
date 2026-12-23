"""A valuation an agent made from registered deeds, and the letterhead it goes out under."""

from datetime import UTC, date, datetime
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from db.database import Base


class DeedValuation(Base):
    """The deeds as they were on the day, and which of them the agent left out and why.

    The numbers are not kept: they follow from the deeds, so nobody can change the one
    without the other. The deeds are a copy, because the register is loaded anew.
    """

    __tablename__ = "deed_valuations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    street: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    number: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    area_sqm: Mapped[float] = mapped_column(Float, nullable=False)
    # secondary, primary or any
    market: Mapped[str] = mapped_column(String(10), default="secondary", nullable=False)
    valued_on: Mapped[date] = mapped_column(Date, nullable=False)
    # The county of the deeds, to show how good the estimates are there.
    county: Mapped[Optional[str]] = mapped_column(String(4), nullable=True)
    # Whether the flat was found on the map. Without it the distances are not known.
    located: Mapped[bool] = mapped_column(default=False, nullable=False)
    deeds: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    # The id of a deed and why the agent left it out.
    left_out: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    share_token: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, unique=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class AgentBrand(Base):
    """What stands at the head of a report: whose it is, and how to reach them."""

    __tablename__ = "agent_brands"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    company: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    person: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # A JPEG made of what was sent, as every photo here is.
    logo: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
