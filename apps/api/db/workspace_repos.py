"""Reading and writing what an agent works with. Every read is one agent's."""

from datetime import UTC, datetime, timedelta
from typing import Any, Optional, Sequence

from sqlalchemy import Row, Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.models import AgentProperty, Shortlist, ShortlistItem

_COLUMNS = frozenset(AgentProperty.__table__.columns.keys()) - {"id", "user_id", "details"}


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


def with_words[*T](query: Select[*T], words: Optional[str]) -> Select[*T]:
    """Only the properties whose title, place or number has these words."""
    if not words:
        return query
    fields = ("title", "address", "city", "district", "reference")
    return query.where(
        or_(*(getattr(AgentProperty, name).icontains(words, autoescape=True) for name in fields))
    )


async def newest_page[*T](
    session: AsyncSession, query: Select[*T], limit: int, offset: int
) -> tuple[Sequence[Row[*T]], int]:
    """The newest properties first, and how many there are in all."""
    counted = query.with_only_columns(AgentProperty.id).subquery()
    total = await session.scalar(select(func.count()).select_from(counted)) or 0
    newest = query.order_by(AgentProperty.created_at.desc(), AgentProperty.id)
    return (await session.execute(newest.limit(limit).offset(offset))).all(), total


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

    async def add(self, rows: Sequence[tuple[str, dict[str, Any]]]) -> None:
        """The first row of the sheet is the newest, so the list reads like the sheet."""
        now = datetime.now(UTC)
        for position, (key, facts) in enumerate(rows):
            row = AgentProperty(
                user_id=self.user_id,
                source_key=key,
                created_at=now - timedelta(microseconds=position),
            )
            write_facts(row, facts)
            self.session.add(row)
        await self.session.flush()

    async def page(
        self, words: Optional[str], limit: int, offset: int
    ) -> tuple[list[AgentProperty], int]:
        """The newest first, and how many there are in all."""
        mine = with_words(select(AgentProperty).where(AgentProperty.user_id == self.user_id), words)
        rows, total = await newest_page(self.session, mine, limit, offset)
        return [row[0] for row in rows], total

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
