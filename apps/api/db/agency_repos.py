"""Reading and writing the agency: its people, its links, and their listings."""

from datetime import UTC, datetime, timedelta
from typing import Optional

from sqlalchemy import ColumnElement, delete, false, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

import extensions
from core.security_utils import hash_fingerprint
from db.models import Agency, AgencyInvitation, AgencyMember, AgentProperty
from db.row_rules import as_the_system
from db.schemas.workspace import ListingQuery
from db.workspace_repos import FoundListings, find_listings

OWNER, AGENT, VIEWER = "owner", "agent", "viewer"

# The agency of an installation where no extension decides who opens one. The second
# one meets the primary key.
THE_AGENCY = "agency"

INVITATION_LIFE = timedelta(days=7)


def _hash(token: str) -> str:
    return hash_fingerprint(token, length=64)


def _open_now() -> ColumnElement[bool]:
    return AgencyInvitation.expires_at > datetime.now(UTC)


class AgencyRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def exists(self) -> bool:
        async with as_the_system(self.session):
            return bool(await self.session.scalar(select(func.count()).select_from(Agency)))

    async def open(self, name: str, owner_id: str, agency_id: str = THE_AGENCY) -> AgencyMember:
        async with as_the_system(self.session):
            self.session.add(Agency(id=agency_id, name=name))
            await self.session.flush()
            return await self.add(agency_id, owner_id, OWNER)

    async def close(self, agency_id: str) -> None:
        """The people and the links go with it. Nobody's listings do."""
        agency = await self.session.get(Agency, agency_id)
        gone = await self.session.scalar(
            delete(Agency).where(Agency.id == agency_id).returning(Agency.id)
        )
        # Of two who close it at once, the one who did tells of it.
        if agency is not None and gone:
            extensions.note_closed_agency(self.session, agency)

    async def lock(self, agency_id: str) -> None:
        """One change of the people at a time, or two owners step down at once."""
        await self._hold(Agency.id == agency_id)

    async def lock_opening(self) -> None:
        """One agency opens at a time. There is no row to hold yet."""
        if self.session.get_bind().dialect.name == "postgresql":
            await self.session.execute(text("LOCK TABLE agencies IN SHARE ROW EXCLUSIVE MODE"))
        else:
            await self._hold(false())

    async def _hold(self, which: ColumnElement[bool]) -> None:
        """Write the rows as they are: PostgreSQL then holds them, and SQLite the database.

        SQLite has no `FOR UPDATE`. What is read after this stays true until the commit.
        """
        await self.session.execute(
            update(Agency)
            .where(which)
            .values(name=Agency.name)
            .execution_options(synchronize_session=False)
        )

    async def membership(self, user_id: str) -> Optional[AgencyMember]:
        found: Optional[AgencyMember] = await self.session.scalar(
            select(AgencyMember)
            .where(AgencyMember.user_id == user_id)
            .execution_options(populate_existing=True)
        )
        return found

    async def add(self, agency_id: str, user_id: str, role: str) -> AgencyMember:
        member = AgencyMember(agency_id=agency_id, user_id=user_id, role=role)
        self.session.add(member)
        await self.session.flush()
        await self.session.refresh(member, ["agency", "user"])
        return member

    async def members(self, agency_id: str) -> list[AgencyMember]:
        found = await self.session.scalars(
            select(AgencyMember)
            .where(AgencyMember.agency_id == agency_id)
            .order_by(AgencyMember.created_at, AgencyMember.id)
        )
        return list(found)

    async def member(self, agency_id: str, member_id: str) -> Optional[AgencyMember]:
        """One of this agency's people. Anybody else is not there."""
        found: Optional[AgencyMember] = await self.session.scalar(
            select(AgencyMember)
            .where(AgencyMember.id == member_id, AgencyMember.agency_id == agency_id)
            .execution_options(populate_existing=True)
        )
        return found

    async def remove(self, member: AgencyMember) -> None:
        await self.session.execute(delete(AgencyMember).where(AgencyMember.id == member.id))

    async def is_last_owner(self, member: AgencyMember) -> bool:
        others = select(func.count(AgencyMember.id)).where(
            AgencyMember.agency_id == member.agency_id,
            AgencyMember.role == OWNER,
            AgencyMember.id != member.id,
        )
        return member.role == OWNER and not await self.session.scalar(others)

    async def invitations(self, agency_id: str) -> list[AgencyInvitation]:
        found = await self.session.scalars(
            select(AgencyInvitation)
            .where(AgencyInvitation.agency_id == agency_id, _open_now())
            .order_by(AgencyInvitation.created_at, AgencyInvitation.id)
        )
        return list(found)

    async def invite(self, author: AgencyMember, role: str, token: str) -> AgencyInvitation:
        await self.session.execute(
            delete(AgencyInvitation).where(
                AgencyInvitation.agency_id == author.agency_id, ~_open_now()
            )
        )
        invitation = AgencyInvitation(
            agency_id=author.agency_id,
            invited_by=author.id,
            role=role,
            token_hash=_hash(token),
            expires_at=datetime.now(UTC) + INVITATION_LIFE,
        )
        self.session.add(invitation)
        await self.session.flush()
        return invitation

    async def invitation(self, token: str) -> Optional[AgencyInvitation]:
        """The invitation behind a link, while whoever made it is still an owner."""
        # Whoever holds the link is not a member yet.
        async with as_the_system(self.session):
            found: Optional[AgencyInvitation] = await self.session.scalar(
                select(AgencyInvitation)
                .join(AgencyMember, AgencyMember.id == AgencyInvitation.invited_by)
                .where(
                    AgencyInvitation.token_hash == _hash(token),
                    AgencyMember.role == OWNER,
                    _open_now(),
                )
            )
        return found

    async def take_back(self, agency_id: str, invitation_id: str) -> bool:
        """Whether there was one to take. The one who deletes it is the one who has it."""
        gone = await self.session.scalar(
            delete(AgencyInvitation)
            .where(AgencyInvitation.id == invitation_id, AgencyInvitation.agency_id == agency_id)
            .returning(AgencyInvitation.id)
        )
        return gone is not None

    async def listings_of_colleagues(self, me: AgencyMember, query: ListingQuery) -> FoundListings:
        """What the others have, each with the name of its agent."""
        colleagues = select(AgencyMember.user_id).where(
            AgencyMember.agency_id == me.agency_id, AgencyMember.id != me.id
        )
        return await find_listings(self.session, AgentProperty.user_id.in_(colleagues), query)

    async def to_hand_over(
        self, giver_id: str, receiver_id: str
    ) -> tuple[list[AgentProperty], int]:
        """The listings that can go from one to the other, and how many have to stay.

        One stays when the other one goes by the same number already.
        """
        there = set(
            await self.session.scalars(
                select(AgentProperty.source_key).where(AgentProperty.user_id == receiver_id)
            )
        )
        rows = await self.session.scalars(
            select(AgentProperty).where(AgentProperty.user_id == giver_id)
        )
        theirs = list(rows)
        moving = [row for row in theirs if row.source_key is None or row.source_key not in there]
        return moving, len(theirs) - len(moving)


async def close_what_nobody_owns(session: AsyncSession, leaving: str) -> None:
    """Close the agency whose only owner is about to be deleted."""
    agencies = AgencyRepository(session)
    member = await agencies.membership(leaving)
    if member is None:
        return
    await agencies.lock(member.agency_id)
    # Somebody may have made them an owner, or taken them out, while this one waited.
    member = await agencies.membership(leaving)
    if member and await agencies.is_last_owner(member):
        await agencies.close(member.agency_id)
