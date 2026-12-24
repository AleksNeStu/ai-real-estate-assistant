"""An agency: its people, and the links that let more of them in."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.database import Base
from db.models.auth import User

from .workspace import _belongs_to, _id, _now


class Agency(Base):
    """Agents who see each other's listings.

    The id is given by whoever opens the agency (`AgencyRepository.open`). It is
    always the same one, so the database itself keeps it to one, unless an extension
    decides who opens an agency: then each has an id of its own.
    """

    __tablename__ = "agencies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = _now()


class AgencyMember(Base):
    """A person of the agency, and what they may do there.

    `User.role` says who has a workspace at all. This is about one agency, so it
    is not in the token and it goes when the person leaves.
    """

    __tablename__ = "agency_members"

    id: Mapped[str] = _id()
    agency_id: Mapped[str] = _belongs_to("agencies.id")
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    # owner, agent or viewer
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = _now()

    agency: Mapped[Agency] = relationship(Agency, lazy="joined")
    user: Mapped[User] = relationship(User, lazy="joined")


class AgencyInvitation(Base):
    """A link that lets one person in. Only its hash is here.

    It goes with the member who made it: an owner who left invites nobody.
    """

    __tablename__ = "agency_invitations"

    id: Mapped[str] = _id()
    agency_id: Mapped[str] = _belongs_to("agencies.id")
    invited_by: Mapped[str] = _belongs_to("agency_members.id")
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = _now()

    agency: Mapped[Agency] = relationship(Agency, lazy="joined")
