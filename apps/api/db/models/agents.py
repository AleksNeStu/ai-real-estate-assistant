"""Agent goal, deal, commission and broker models."""

from datetime import UTC, datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.database import Base

from .auth import User
from .leads import Lead

# =============================================================================
# Agent Performance Analytics Models
# =============================================================================


class Deal(Base):
    """Deal model for tracking closed transactions.

    Created when a lead's status changes to 'converted'.
    Tracks the full deal lifecycle from offer to closing.
    """

    __tablename__ = "deals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # Lead reference
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Property reference (nullable - may be off-platform deal)
    property_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Agent reference
    #
    # The rule says "the deal stays, the agent link goes" - which only works
    # if the column can hold a null. It could not, so the rule could never be
    # carried out: with foreign keys enforced the parent's delete was refused
    # with "NOT NULL constraint failed". A deal outlives its agent.
    agent_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Deal details
    deal_type: Mapped[str] = mapped_column(String(20), nullable=False)  # sale, rent
    property_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    property_city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    property_district: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Financial
    deal_value: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="EUR")

    # Deal stages
    status: Mapped[str] = mapped_column(
        String(20), default="offer_submitted", nullable=False
    )  # offer_submitted, offer_accepted, contract_signed, closed, fell_through

    # Timestamps for time tracking
    offer_submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    offer_accepted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    contract_signed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Metadata
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # Relationships
    lead: Mapped["Lead"] = relationship("Lead", backref="deals")
    agent: Mapped[Optional["User"]] = relationship("User", backref="deals")
    commissions: Mapped[list["Commission"]] = relationship(
        "Commission", back_populates="deal", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_deals_agent_status", "agent_id", "status"),
        Index("ix_deals_closed_at", "closed_at"),
    )

    def __repr__(self) -> str:
        return f"<Deal(id={self.id}, agent_id={self.agent_id[:8] if self.agent_id else 'None'}..., value={self.deal_value}, status={self.status})>"


class Commission(Base):
    """Commission model for tracking agent earnings.

    Supports split commissions and tiered rates.
    """

    __tablename__ = "commissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # References
    deal_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Commission details
    commission_type: Mapped[str] = mapped_column(
        String(20), default="primary"
    )  # primary, split, referral
    commission_rate: Mapped[float] = mapped_column(Float, nullable=False)  # e.g., 0.03 for 3%
    commission_amount: Mapped[float] = mapped_column(Float, nullable=False)

    # Status
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False
    )  # pending, approved, paid, clawed_back

    # Payment tracking
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Metadata
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # Relationships
    deal: Mapped["Deal"] = relationship("Deal", back_populates="commissions")
    agent: Mapped[Optional["User"]] = relationship("User", backref="commissions")

    def __repr__(self) -> str:
        return f"<Commission(id={self.id}, deal_id={self.deal_id[:8]}..., amount={self.commission_amount}, status={self.status})>"


class AgentGoal(Base):
    """Agent goal model for tracking performance targets.

    Supports multiple goal types (leads, deals, revenue).
    """

    __tablename__ = "agent_goals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Goal details
    goal_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # leads, deals, revenue, gci (gross commission income)
    target_value: Mapped[float] = mapped_column(Float, nullable=False)
    current_value: Mapped[float] = mapped_column(Float, default=0)

    # Period
    period_type: Mapped[str] = mapped_column(
        String(10), nullable=False
    )  # daily, weekly, monthly, quarterly, yearly
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    achieved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # Relationships
    agent: Mapped[Optional["User"]] = relationship("User", backref="goals")

    __table_args__ = (
        Index("ix_agent_goals_agent_active", "agent_id", "is_active"),
        Index("ix_agent_goals_period", "period_start", "period_end"),
    )

    def __repr__(self) -> str:
        return f"<AgentGoal(id={self.id}, agent_id={self.agent_id[:8]}..., type={self.goal_type}, target={self.target_value})>"


# =============================================================================
# Agent/Broker System Models
# =============================================================================


class AgentProfile(Base):
    """Agent/broker professional profile linked to User.

    Stores professional information for real estate agents including
    agency details, specializations, ratings, and contact information.
    """

    __tablename__ = "agent_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # Professional Information
    agency_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    agency_id: Mapped[Optional[str]] = mapped_column(
        String(36), nullable=True, index=True
    )  # For multi-tenancy
    license_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    license_state: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )  # For regional licensing

    # Contact (professional, can differ from User.email)
    professional_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    professional_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    office_address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Specialization
    specialties: Mapped[Optional[list]] = mapped_column(
        JSON, nullable=True
    )  # ["residential", "commercial", "luxury"]
    service_areas: Mapped[Optional[list]] = mapped_column(
        JSON, nullable=True
    )  # ["Berlin", "Munich"]
    property_types: Mapped[Optional[list]] = mapped_column(
        JSON, nullable=True
    )  # ["apartment", "house", "investment"]
    languages: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)  # ["en", "de", "pl"]

    # Rating & Reviews
    average_rating: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_reviews: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_sales: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # Track record
    total_rentals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Status
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    verification_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Media
    profile_image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", backref="agent_profile")
    listings: Mapped[list["AgentListing"]] = relationship(
        "AgentListing", back_populates="agent", cascade="all, delete-orphan"
    )
    inquiries: Mapped[list["AgentInquiry"]] = relationship(
        "AgentInquiry", back_populates="agent", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_agent_profiles_agency", "agency_id"),
        Index("ix_agent_profiles_rating", "average_rating"),
    )

    def __repr__(self) -> str:
        return f"<AgentProfile(id={self.id[:8]}..., user_id={self.user_id[:8]}..., agency={self.agency_name})>"


class AgentListing(Base):
    """Links agents to properties they represent.

    An agent can have multiple listings, and a property can have
    multiple agents (co-listing). Supports both sale and rental listings.
    """

    __tablename__ = "agent_listings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agent_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("agent_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,  # ChromaDB property ID
    )
    listing_type: Mapped[str] = mapped_column(
        String(20), default="sale", nullable=False
    )  # sale, rent, both
    is_primary: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )  # Primary agent for property
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    commission_rate: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )  # Optional override
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    # Relationships
    agent: Mapped["AgentProfile"] = relationship("AgentProfile", back_populates="listings")

    __table_args__ = (Index("uq_agent_listing", "agent_id", "property_id", unique=True),)

    def __repr__(self) -> str:
        return f"<AgentListing(agent_id={self.agent_id[:8]}..., property_id={self.property_id[:8]}..., type={self.listing_type})>"


class AgentInquiry(Base):
    """Contact inquiries sent to agents.

    Stores all contact form submissions from users/visitors to agents.
    Can be linked to a specific property or be general inquiries.
    """

    __tablename__ = "agent_inquiries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agent_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("agent_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # The card this belongs to. It goes with the card.
    client_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=True, index=True
    )

    # Inquirer info (can be anonymous or registered)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    visitor_id: Mapped[Optional[str]] = mapped_column(
        String(36), nullable=True, index=True
    )  # For anonymous
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Inquiry details
    property_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    inquiry_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # general, property, financing
    message: Mapped[str] = mapped_column(Text, nullable=False)

    # Status
    status: Mapped[str] = mapped_column(
        String(20), default="new", nullable=False
    )  # new, read, responded, closed

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    agent: Mapped["AgentProfile"] = relationship("AgentProfile", back_populates="inquiries")
    user: Mapped[Optional["User"]] = relationship("User", backref="agent_inquiries")

    __table_args__ = (
        Index("ix_inquiries_status", "status"),
        Index("ix_inquiries_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<AgentInquiry(id={self.id[:8]}..., agent_id={self.agent_id[:8]}..., type={self.inquiry_type}, status={self.status})>"


class ViewingAppointment(Base):
    """Scheduled property viewings with agents.

    Manages viewing appointment requests, confirmations, and cancellations.
    Supports both registered users and anonymous visitors.
    """

    __tablename__ = "viewing_appointments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agent_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("agent_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # The card this belongs to. It goes with the card.
    client_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=True, index=True
    )

    # Client info
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    visitor_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    client_name: Mapped[str] = mapped_column(String(255), nullable=False)
    client_email: Mapped[str] = mapped_column(String(255), nullable=False)
    client_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Property
    property_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    # Scheduling
    proposed_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confirmed_datetime: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)

    # Status
    status: Mapped[str] = mapped_column(
        String(20), default="requested", nullable=False
    )  # requested, confirmed, cancelled, completed
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    agent: Mapped["AgentProfile"] = relationship("AgentProfile", backref="viewing_appointments")
    user: Mapped[Optional["User"]] = relationship("User", backref="viewing_appointments")

    __table_args__ = (
        Index("ix_appointments_datetime", "proposed_datetime"),
        Index("ix_appointments_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<ViewingAppointment(id={self.id[:8]}..., agent_id={self.agent_id[:8]}..., status={self.status})>"
