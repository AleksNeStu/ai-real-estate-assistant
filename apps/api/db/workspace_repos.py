"""Reading and writing what an agent works with. Every read is one agent's."""

from datetime import UTC, datetime, timedelta
from typing import Any, Optional, Sequence

from sqlalchemy import ColumnElement, and_, delete, func, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.text import fold
from db.models import AgentProperty, Shortlist, ShortlistItem

_COLUMNS = frozenset(AgentProperty.__table__.columns.keys()) - {
    "id",
    "user_id",
    "details",
    "search_text",
}


def write_facts(row: AgentProperty, facts: dict[str, Any]) -> None:
    """Put the facts where they are kept: a column of their own, or the details."""
    details = dict(row.details or {})
    for name, value in facts.items():
        if name in _COLUMNS:
            setattr(row, name, value)
        elif value is None:
            details.pop(name, None)
        else:
            details[name] = value
    # A new object: a change inside the old one would go unnoticed.
    row.details = details


def read_facts(row: AgentProperty) -> dict[str, Any]:
    """Every fact of the property, wherever it is kept."""
    return {**row.details, **{name: getattr(row, name) for name in _COLUMNS}, "id": row.id}


NEWEST_FIRST = (AgentProperty.created_at.desc(), AgentProperty.id)


def has_words(words: Optional[str]) -> ColumnElement[bool]:
    """The title, the place or the number has each of these words. No words, no condition."""
    return and_(
        true(),
        *(
            AgentProperty.search_text.contains(word, autoescape=True)
            for word in fold(words or "").split()
        ),
    )


class AgentPropertyRepository:
    """The properties of one agent."""

    def __init__(self, session: AsyncSession, user_id: str):
        self.session = session
        self.user_id = user_id

    async def count(self) -> int:
        mine = select(func.count(AgentProperty.id)).where(AgentProperty.user_id == self.user_id)
        return int(await self.session.scalar(mine) or 0)

    async def known(self, keys: Sequence[str]) -> set[str]:
        """Which of these rows came in before."""
        found = await self.session.scalars(
            select(AgentProperty.source_key).where(
                AgentProperty.user_id == self.user_id, AgentProperty.source_key.in_(keys)
            )
        )
        return {key for key in found if key}

    async def add(self, rows: Sequence[tuple[str, dict[str, Any]]]) -> list[AgentProperty]:
        """The first row of the sheet is the newest, so the list reads like the sheet."""
        now = datetime.now(UTC)
        added = []
        for position, (key, facts) in enumerate(rows):
            row = AgentProperty(
                user_id=self.user_id,
                source_key=key,
                created_at=now - timedelta(microseconds=position),
            )
            write_facts(row, facts)
            added.append(row)
        self.session.add_all(added)
        await self.session.flush()
        return added

    async def page(
        self, words: Optional[str], limit: int, offset: int
    ) -> tuple[list[AgentProperty], int]:
        """The newest first, and how many there are in all."""
        mine = select(AgentProperty).where(AgentProperty.user_id == self.user_id, has_words(words))
        total = await self.session.scalar(select(func.count()).select_from(mine.subquery())) or 0
        rows = await self.session.scalars(mine.order_by(*NEWEST_FIRST).limit(limit).offset(offset))
        return list(rows), total

    async def has_another(self, key: str, than: Optional[str] = None) -> bool:
        """Whether another property of this agent goes by this key."""
        found = select(AgentProperty.id).where(
            AgentProperty.user_id == self.user_id,
            AgentProperty.source_key == key,
            AgentProperty.id.is_distinct_from(than),
        )
        return await self.session.scalar(found) is not None

    async def delete(self, property_id: str) -> bool:
        """Whether there was one. The shortlists it was in go on without it."""
        gone = await self.session.scalar(
            delete(AgentProperty)
            .where(AgentProperty.id == property_id, AgentProperty.user_id == self.user_id)
            .returning(AgentProperty.id)
        )
        return gone is not None

    async def by_ids(self, ids: Sequence[str]) -> list[AgentProperty]:
        """In the order they were asked for. One that is not this agent's is missing."""
        found = await self.session.scalars(
            select(AgentProperty).where(
                AgentProperty.user_id == self.user_id, AgentProperty.id.in_(ids)
            )
        )
        by_id = {row.id: row for row in found}
        return [by_id[key] for key in dict.fromkeys(ids) if key in by_id]


_WITH_ITEMS = selectinload(Shortlist.items).selectinload(ShortlistItem.property)


class ShortlistRepository:
    """Shortlists: an agent's own, and the one behind a link."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self, user_id: str, name: str, properties: Sequence[AgentProperty]
    ) -> Shortlist:
        shortlist = Shortlist(user_id=user_id, name=name)
        self.session.add(shortlist)
        await self.session.flush()
        self.session.add_all(
            ShortlistItem(
                user_id=user_id, shortlist_id=shortlist.id, property_id=row.id, position=position
            )
            for position, row in enumerate(properties)
        )
        await self.session.flush()
        return shortlist

    async def own(self, shortlist_id: str, user_id: str) -> Optional[Shortlist]:
        found = await self.session.execute(
            select(Shortlist)
            .where(Shortlist.id == shortlist_id, Shortlist.user_id == user_id)
            .options(_WITH_ITEMS)
            .execution_options(populate_existing=True)
        )
        return found.scalar_one_or_none()

    async def shared(self, token: str) -> Optional[Shortlist]:
        """The shortlist behind a link, for anyone who has the link."""
        found = await self.session.execute(
            select(Shortlist)
            .where(Shortlist.share_token == token)
            .options(_WITH_ITEMS)
            .execution_options(populate_existing=True)
        )
        return found.scalar_one_or_none()

    async def shared_item(self, token: str, item_id: str) -> Optional[ShortlistItem]:
        """A line of the shortlist behind the link. Another list's line is not there."""
        found = await self.session.execute(
            select(ShortlistItem)
            .join(Shortlist, Shortlist.id == ShortlistItem.shortlist_id)
            .where(Shortlist.share_token == token, ShortlistItem.id == item_id)
            .options(selectinload(ShortlistItem.property))
        )
        return found.scalar_one_or_none()

    async def summaries(
        self, user_id: str, limit: int, offset: int
    ) -> tuple[list[tuple[Shortlist, int, int]], int]:
        """Each shortlist with its size and with how many of it the client liked."""
        mine = Shortlist.user_id == user_id
        total = await self.session.scalar(select(func.count(Shortlist.id)).where(mine)) or 0
        rows = await self.session.execute(
            select(
                Shortlist,
                func.count(ShortlistItem.id),
                func.count(ShortlistItem.id).filter(ShortlistItem.reaction == "liked"),
            )
            .outerjoin(ShortlistItem, ShortlistItem.shortlist_id == Shortlist.id)
            .where(mine)
            .group_by(Shortlist.id)
            .order_by(Shortlist.created_at.desc(), Shortlist.id)
            .limit(limit)
            .offset(offset)
        )
        return [(row[0], row[1], row[2]) for row in rows], total
