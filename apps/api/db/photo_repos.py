"""The photos of agents' properties. A picture leaves the database here and nowhere else."""

from typing import Optional, Sequence

from sqlalchemy import ColumnElement, Select, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from db.models import AgencyMember, AgentProperty, AgentPropertyPhoto, Shortlist, ShortlistItem


def seen_by(user_id: str) -> ColumnElement[bool]:
    """The property is theirs, or a colleague's."""
    me, colleague = aliased(AgencyMember), aliased(AgencyMember)
    colleagues = (
        select(colleague.user_id)
        .join(me, me.agency_id == colleague.agency_id)
        .where(me.user_id == user_id)
    )
    return or_(AgentProperty.user_id == user_id, AgentProperty.user_id.in_(colleagues))


def _of_another_agency() -> Select[str]:
    """The properties whose agent is in one agency while the line is of somebody in another."""
    me, other = aliased(AgencyMember), aliased(AgencyMember)
    return (
        select(AgentProperty.id)
        .join(other, other.user_id == AgentProperty.user_id)
        .join(me, me.agency_id != other.agency_id)
        .where(me.user_id == ShortlistItem.user_id)
        .correlate(ShortlistItem)
    )


# The lines of a shortlist that are shown, to its agent and behind its link. An agent
# who went to another agency leaves the properties of the first one behind.
SHOWN = ShortlistItem.property_id.not_in(_of_another_agency())


class PhotoRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _picture(self, size: str, *conditions: ColumnElement[bool]) -> Optional[bytes]:
        column = AgentPropertyPhoto.large if size == "large" else AgentPropertyPhoto.small
        found: Optional[bytes] = await self.session.scalar(select(column).where(*conditions))
        return found

    async def picture(self, photo_id: str, size: str) -> Optional[bytes]:
        return await self._picture(size, AgentPropertyPhoto.id == photo_id)

    async def for_agent(
        self, user_id: str, property_id: str, photo_id: str, size: str
    ) -> Optional[bytes]:
        theirs = select(AgentProperty.id).where(AgentProperty.id == property_id, seen_by(user_id))
        return await self._picture(
            size, AgentPropertyPhoto.id == photo_id, AgentPropertyPhoto.property_id.in_(theirs)
        )

    async def behind_a_link(self, token: str, photo_id: str, size: str) -> Optional[bytes]:
        shown = (
            select(ShortlistItem.property_id)
            .join(Shortlist, Shortlist.id == ShortlistItem.shortlist_id)
            .where(Shortlist.share_token == token, SHOWN)
        )
        return await self._picture(
            size, AgentPropertyPhoto.id == photo_id, AgentPropertyPhoto.property_id.in_(shown)
        )

    async def of(self, property_id: str) -> list[AgentPropertyPhoto]:
        """In their order, as the database has them now."""
        found = await self.session.scalars(
            select(AgentPropertyPhoto)
            .where(AgentPropertyPhoto.property_id == property_id)
            .order_by(AgentPropertyPhoto.position, AgentPropertyPhoto.created_at)
        )
        return list(found)

    async def bytes_of(self, user_id: str) -> int:
        """What the photos of an account take."""
        taken = (
            select(func.sum(AgentPropertyPhoto.size))
            .join(AgentProperty, AgentProperty.id == AgentPropertyPhoto.property_id)
            .where(AgentProperty.user_id == user_id)
        )
        return int(await self.session.scalar(taken) or 0)

    async def bytes_of_all(self) -> int:
        return int(await self.session.scalar(select(func.sum(AgentPropertyPhoto.size))) or 0)

    async def add(self, photo: AgentPropertyPhoto) -> AgentPropertyPhoto:
        self.session.add(photo)
        await self.session.flush()
        return photo

    async def arrange(self, photos: Sequence[AgentPropertyPhoto]) -> None:
        for position, photo in enumerate(photos):
            photo.position = position
        await self.session.flush()

    async def delete(self, property_id: str, photo_id: str) -> bool:
        gone = await self.session.scalar(
            delete(AgentPropertyPhoto)
            .where(AgentPropertyPhoto.id == photo_id, AgentPropertyPhoto.property_id == property_id)
            .returning(AgentPropertyPhoto.id)
        )
        return gone is not None
