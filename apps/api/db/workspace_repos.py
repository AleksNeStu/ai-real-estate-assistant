"""Reading and writing what an agent works with. Every read is one agent's."""

from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple, Optional, Sequence

from sqlalchemy import ColumnElement, and_, delete, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, selectinload

from core.text import fold
from db.models import AgentProperty, Shortlist, ShortlistItem, User
from db.photo_repos import SHOWN, seen_by
from db.schemas.workspace import ListingQuery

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
    columns = {name: getattr(row, name) for name in _COLUMNS}
    return {**row.details, **columns, "id": row.id, "photos": row.photos}


_NEWEST_FIRST = (AgentProperty.created_at.desc(), AgentProperty.id)


def _between(
    column: InstrumentedAttribute[Optional[float]], low: Optional[float], high: Optional[float]
) -> list[ColumnElement[bool]]:
    return [
        *([] if low is None else [column >= low]),
        *([] if high is None else [column <= high]),
    ]


def matching(query: ListingQuery, cities: Sequence[str]) -> ColumnElement[bool]:
    """The condition of a search. `cities` are the spellings the city can be found under."""
    conditions = [
        AgentProperty.search_text.contains(word, autoescape=True)
        for word in fold(query.q or "").split()
    ]
    energy_rating = AgentProperty.details["energy_rating"].as_string()
    for stated, wanted in (
        (AgentProperty.listing_type, query.listing_type),
        (AgentProperty.property_type, query.property_type),
        (energy_rating, query.energy_rating),
    ):
        if wanted:
            conditions.append(stated == wanted)
    if query.has_photos is not None:
        has_some = AgentProperty.photos.any()
        conditions.append(has_some if query.has_photos else ~has_some)
    if query.city:
        spelled = [city for city in cities if fold(city) == fold(query.city)]
        conditions.append(AgentProperty.city.in_(spelled))
    price = _between(AgentProperty.price, query.min_price, query.max_price)
    if price:
        conditions += [*price, AgentProperty.currency == query.currency]
    conditions += _between(AgentProperty.area_sqm, query.min_area, query.max_area)
    conditions += _between(AgentProperty.rooms, query.min_rooms, query.max_rooms)
    return and_(true(), *conditions)


class FoundListings(NamedTuple):
    """One page of a search, each property with the name of its agent."""

    rows: list[tuple[AgentProperty, Optional[str]]]
    total: int
    cities: list[str]


async def find_listings(
    session: AsyncSession, whose: ColumnElement[bool], query: ListingQuery
) -> FoundListings:
    """The newest first. The rows are the listings, so a change is found at once."""
    spellings = sorted(await session.scalars(select(AgentProperty.city).where(whose).distinct()))
    found = (
        select(AgentProperty, User.full_name)
        .join(User, User.id == AgentProperty.user_id)
        .where(whose, matching(query, spellings))
    )
    total = await session.scalar(select(func.count()).select_from(found.subquery())) or 0
    page = found.order_by(*_NEWEST_FIRST)
    rows = await session.execute(page.limit(query.limit).offset(query.offset))
    cities = {fold(city): city for city in reversed(spellings)}
    return FoundListings(
        [(row[0], row[1]) for row in rows], total, [cities[key] for key in sorted(cities)]
    )


class AgentPropertyRepository:
    """The properties of one agent."""

    def __init__(self, session: AsyncSession, user_id: str):
        self.session = session
        self.user_id = user_id

    async def count(self) -> int:
        mine = select(func.count(AgentProperty.id)).where(AgentProperty.user_id == self.user_id)
        return int(await self.session.scalar(mine) or 0)

    async def known(self, keys: Sequence[str]) -> dict[str, AgentProperty]:
        """The rows that came in before, by what they go by."""
        found = await self.session.scalars(
            select(AgentProperty).where(
                AgentProperty.user_id == self.user_id, AgentProperty.source_key.in_(keys)
            )
        )
        return {row.source_key: row for row in found if row.source_key}

    async def add(self, rows: Sequence[tuple[str, dict[str, Any]]]) -> list[AgentProperty]:
        """The first row of the sheet is the newest, so the list reads like the sheet."""
        now = datetime.now(UTC)
        added = []
        for position, (key, facts) in enumerate(rows):
            row = AgentProperty(
                user_id=self.user_id,
                source_key=key,
                photos=[],
                created_at=now - timedelta(microseconds=position),
            )
            write_facts(row, facts)
            added.append(row)
        self.session.add_all(added)
        await self.session.flush()
        return added

    async def everything(self) -> list[AgentProperty]:
        """All of them, the newest first."""
        mine = select(AgentProperty).where(AgentProperty.user_id == self.user_id)
        return list(await self.session.scalars(mine.order_by(*_NEWEST_FIRST)))

    async def find(self, query: ListingQuery) -> FoundListings:
        return await find_listings(self.session, AgentProperty.user_id == self.user_id, query)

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
        return await self._named(ids, AgentProperty.user_id == self.user_id)

    async def readable(self, ids: Sequence[str]) -> list[AgentProperty]:
        """The same with those of colleagues, which an agent may show to a client."""
        return await self._named(ids, seen_by(self.user_id))

    async def offered(
        self, listing_type: str, max_price: Optional[float], currency: str
    ) -> list[tuple[AgentProperty, Optional[str]]]:
        """What the agent and their colleagues have, each with the name of a colleague.

        A price far above is left out here, so the rest can be looked at one by one.
        """
        found = (
            select(AgentProperty, User.id, User.full_name)
            .join(User, User.id == AgentProperty.user_id)
            .where(seen_by(self.user_id), AgentProperty.listing_type == listing_type)
        )
        if max_price is not None:
            affordable = AgentProperty.price <= max_price
            unknown = AgentProperty.price.is_(None)
            found = found.where(or_(affordable, unknown, AgentProperty.currency != currency))
        rows = await self.session.execute(found)
        return [(row[0], None if row[1] == self.user_id else row[2] or "") for row in rows]

    async def _named(self, ids: Sequence[str], whose: ColumnElement[bool]) -> list[AgentProperty]:
        found = await self.session.scalars(
            select(AgentProperty).where(whose, AgentProperty.id.in_(ids))
        )
        by_id = {row.id: row for row in found}
        return [by_id[key] for key in dict.fromkeys(ids) if key in by_id]


_WITH_ITEMS = selectinload(Shortlist.items.and_(SHOWN)).selectinload(ShortlistItem.property)


class ShortlistRepository:
    """Shortlists: an agent's own, and the one behind a link."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: str,
        name: str,
        properties: Sequence[AgentProperty],
        client_id: Optional[str] = None,
    ) -> Shortlist:
        shortlist = Shortlist(user_id=user_id, name=name, client_id=client_id)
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
            .where(Shortlist.share_token == token, ShortlistItem.id == item_id, SHOWN)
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
            .outerjoin(ShortlistItem, and_(ShortlistItem.shortlist_id == Shortlist.id, SHOWN))
            .where(mine)
            .group_by(Shortlist.id)
            .order_by(Shortlist.created_at.desc(), Shortlist.id)
            .limit(limit)
            .offset(offset)
        )
        return [(row[0], row[1], row[2]) for row in rows], total
