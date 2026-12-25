"""Repository for the registered sales — the official price register (RCN).

Every read and write of ``property_transactions`` goes through here, so the
rules about what a transaction looks like and how it is keyed live in one
place. The rows are turned back into :class:`RCNTransaction` objects on the
way out, so the valuation service never has to know that a database exists.
"""

from datetime import date
from itertools import islice
from typing import Collection, Iterable, NamedTuple, Optional, Sequence

from sqlalchemy import and_, delete, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from data.rcn.rcn_models import RCNAddress, RCNTransaction
from db.models import PropertyTransaction


def to_transaction(row: PropertyTransaction) -> RCNTransaction:
    """Turn a stored row back into a transaction."""
    return RCNTransaction(
        external_id=row.external_id,
        teryt=row.teryt or "",
        address=RCNAddress(
            city=row.city,
            street=row.street,
            number=row.number or "",
        ),
        area_sqm=row.area_sqm,
        price=row.price_brutto,
        transaction_date=row.transaction_date,
        market=row.market_type or "",
        rooms=row.rooms,
        floor=row.floor,
        deed_reference=row.deed_reference or "",
        x=row.x_2180,
        y=row.y_2180,
        transaction_id=row.transaction_id or "",
        source_url=row.source_url or "",
    )


async def county_sales(
    session: AsyncSession, teryt: str, since: Optional[date] = None
) -> tuple[set[str], int]:
    """The names of every sale stored for a county, and how many different sales they are.

    The second number counts the days a refresh reads, and counts a sale an older version
    stored twice as one.
    """
    sale = PropertyTransaction
    rows = await session.execute(
        select(
            sale.external_id,
            sale.transaction_id,
            sale.transaction_date,
            sale.area_sqm,
            sale.price_brutto,
        ).where(sale.teryt == teryt)
    )
    names: set[str] = set()
    different = set()
    for name, transaction, day, area, price in rows:
        names.add(name)
        if since is None or day >= since:
            different.add((transaction, day, area, price))
    return names, len(different)


async def still_stored(session: AsyncSession, names: Sequence[str]) -> set[str]:
    """Which of these sales the register still holds."""
    found: set[str] = set()
    for start in range(0, len(names), 500):
        some = PropertyTransaction.external_id.in_(names[start : start + 500])
        found.update(await session.scalars(select(PropertyTransaction.external_id).where(some)))
    return found


async def replace_county(
    session: AsyncSession, gone: Collection[str], new: Iterable[PropertyTransaction]
) -> None:
    """Take sales of a county out and put others in, both or neither.

    The new ones are taken a few at a time: a big city has eighty thousand of them, and
    all of them in memory at once is more than a small server has.
    """
    if session.get_bind().dialect.name == "sqlite":
        # What does not fit into its cache SQLite writes to the file before the commit, and
        # nobody can read from then on: for a big city that was most of a minute.
        await session.execute(text("PRAGMA cache_spill = OFF"))
    names = list(gone)
    # A statement takes a limited number of values, on SQLite the fewest.
    for start in range(0, len(names), 500):
        await session.execute(
            delete(PropertyTransaction).where(
                PropertyTransaction.external_id.in_(names[start : start + 500])
            )
        )
    rows = iter(new)
    while some := list(islice(rows, 5_000)):
        session.add_all(some)
        await session.flush()
        for row in some:
            session.expunge(row)
    await session.commit()


class TownSales(NamedTuple):
    """The sales of the towns of one name in one county, and the middle of them."""

    teryt: str
    sales: int
    x: Optional[float]
    y: Optional[float]


async def towns_called(session: AsyncSession, city_norm: str) -> list[TownSales]:
    """Every county that has a town of this name, the one with the most sales first."""
    sale = PropertyTransaction
    count = func.count()
    rows = await session.execute(
        select(sale.teryt, count, func.avg(sale.x_2180), func.avg(sale.y_2180))
        .where(sale.city_norm == city_norm)
        .group_by(sale.teryt)
        .order_by(count.desc(), sale.teryt)
    )
    return [TownSales(teryt or "", sales, x, y) for teryt, sales, x, y in rows]


class TownResales(NamedTuple):
    """The resales of the towns of one name in one county, and the middle of them."""

    city_norm: str
    teryt: str
    city: str
    sales: int
    x: Optional[float]
    y: Optional[float]
    last_sale: date


async def resales_by_town(session: AsyncSession, market: str, since: date) -> list[TownResales]:
    """How many flats of this market were sold in every town of the register."""
    sale = PropertyTransaction
    rows = await session.execute(
        select(
            sale.city_norm,
            sale.teryt,
            func.max(sale.city),
            func.count(),
            func.avg(sale.x_2180),
            func.avg(sale.y_2180),
            func.max(sale.transaction_date),
        )
        .where(
            sale.market_type == market,
            sale.transaction_date.between(since, date.today()),
            sale.price_brutto > 0,
            sale.area_sqm > 0,
            sale.city_norm != "",
        )
        .group_by(sale.city_norm, sale.teryt)
    )
    return [
        TownResales(city_norm, teryt or "", city, sales, x, y, last_sale)
        for city_norm, teryt, city, sales, x, y, last_sale in rows
    ]


async def sales_of_a_place(
    session: AsyncSession,
    since: date,
    names: Sequence[str] = (),
    counties: Sequence[str] = (),
    street_norms: Optional[Sequence[str]] = None,
) -> list[RCNTransaction]:
    """Every sale of a town, of some of its streets or of a county, the latest first.

    A page counts all of them, tens of thousands in a big city, so only what it shows is
    read, and no row object is made.
    """
    sale = PropertyTransaction
    query = select(
        sale.external_id,
        sale.teryt,
        sale.city,
        sale.street,
        sale.number,
        sale.area_sqm,
        sale.price_brutto,
        sale.transaction_date,
        sale.market_type,
        sale.rooms,
        sale.floor,
        sale.deed_reference,
    ).where(sale.transaction_date.between(since, date.today()))
    if names:
        query = query.where(sale.city_norm.in_(names))
    if counties:
        query = query.where(sale.teryt.in_(counties))
    if street_norms is not None:
        query = query.where(sale.street_norm.in_(street_norms))
    rows = await session.execute(query.order_by(sale.transaction_date.desc(), sale.external_id))
    return [
        RCNTransaction(
            external_id=row.external_id,
            teryt=row.teryt or "",
            address=RCNAddress(city=row.city, street=row.street, number=row.number or ""),
            area_sqm=row.area_sqm,
            price=row.price_brutto,
            transaction_date=row.transaction_date,
            market=row.market_type or "",
            rooms=row.rooms,
            floor=row.floor,
            deed_reference=row.deed_reference or "",
        )
        for row in rows
    ]


async def counties_loaded(session: AsyncSession) -> set[str]:
    """The counties this installation holds a sale of."""
    codes = await session.scalars(select(PropertyTransaction.teryt).distinct())
    return {code[:4] for code in codes if code}


async def transactions_for(
    session: AsyncSession,
    city_norm: str,
    street_norm: Optional[str] = None,
    since: Optional[date] = None,
    limit: int = 5000,
    until: Optional[date] = None,
    counties: Sequence[str] = (),
) -> list[RCNTransaction]:
    """The sales registered in one city, most recent first.

    The comparison never needs the whole history, and a busy city registers
    tens of thousands of sales in a couple of years, so the read is bounded
    by both the window and the row limit. The street narrows it further when
    the address names one.

    The upper bound is today. The register carries the occasional deed dated
    in the future - a typo in the starosta's register, not a sale that has
    not happened yet - and the read is ordered by date descending, so such a
    row would sit at the top of the result set and count against the limit
    that the real sales have to share.

    `counties` tells towns of one name apart.
    """
    query = select(PropertyTransaction).where(PropertyTransaction.city_norm == city_norm)
    if counties:
        query = query.where(PropertyTransaction.teryt.in_(counties))
    if street_norm:
        query = query.where(PropertyTransaction.street_norm == street_norm)
    if since is not None:
        query = query.where(PropertyTransaction.transaction_date >= since)
    query = query.where(PropertyTransaction.transaction_date <= (until or date.today()))
    query = query.order_by(PropertyTransaction.transaction_date.desc()).limit(limit)
    result = await session.execute(query)
    return [to_transaction(row) for row in result.scalars().all()]


async def transactions_for_streets(
    session: AsyncSession,
    city_norm: str,
    street_norms: Sequence[str],
    since: Optional[date] = None,
    limit: int = 5000,
    until: Optional[date] = None,
) -> list[RCNTransaction]:
    """The sales registered on several streets of one city.

    A district holds no column of its own in the register - the register knows
    streets - so the district's sales are the sales of the streets it stands
    on. The read is the street read with more than one street in it.
    """
    if not street_norms:
        return []
    query = select(PropertyTransaction).where(PropertyTransaction.city_norm == city_norm)
    query = query.where(PropertyTransaction.street_norm.in_(list(street_norms)))
    if since is not None:
        query = query.where(PropertyTransaction.transaction_date >= since)
    query = query.where(PropertyTransaction.transaction_date <= (until or date.today()))
    query = query.order_by(PropertyTransaction.transaction_date.desc()).limit(limit)
    result = await session.execute(query)
    return [to_transaction(row) for row in result.scalars().all()]


async def streets_of(
    session: AsyncSession, city_norm: str, counties: Sequence[str] = ()
) -> list[str]:
    """Every street of a city the register has a sale on, by its comparable name."""
    street = PropertyTransaction.street_norm
    query = select(street).where(PropertyTransaction.city_norm == city_norm, street != "")
    if counties:
        query = query.where(PropertyTransaction.teryt.in_(counties))
    return list(await session.scalars(query.distinct()))


async def comparable_sales(
    session: AsyncSession,
    city_norm: str,
    since: date,
    until: date,
    areas: tuple[float, float],
    markets: Sequence[str],
    around: Optional[tuple[float, float, float]] = None,
    counties: Sequence[str] = (),
) -> list[RCNTransaction]:
    """The sales of a city that can be compared at all: the size, the days, the market.

    `around` is a point and how far from it, in metres. A sale the register puts
    nowhere is kept: its street may still say that it is near. A big city has more
    than a page can wait for, so only the newest twenty thousand are read.
    """
    sale = PropertyTransaction
    query = select(sale).where(
        sale.city_norm == city_norm,
        sale.transaction_date >= since,
        sale.transaction_date < until,
        sale.area_sqm.between(*areas),
        sale.price_brutto > 0,
    )
    if counties:
        query = query.where(sale.teryt.in_(counties))
    if markets:
        query = query.where(sale.market_type.in_(markets))
    if around is not None:
        x, y, reach = around
        near = and_(
            sale.x_2180.between(x - reach, x + reach), sale.y_2180.between(y - reach, y + reach)
        )
        query = query.where(or_(sale.x_2180.is_(None), near))
    result = await session.execute(query.order_by(sale.transaction_date.desc()).limit(20_000))
    return [to_transaction(row) for row in result.scalars()]


async def count_transactions(
    session: AsyncSession,
    city_norm: str,
    street_norms: Optional[Sequence[str]] = None,
    since: Optional[date] = None,
    until: Optional[date] = None,
) -> int:
    """How many sales the register holds for a place, counted in the database.

    A busy city registers tens of thousands of sales in a year, so the pages
    cannot read them all to count them - the count is asked of the database,
    which answers it without building a row object for every sale.
    """
    query = select(func.count()).select_from(PropertyTransaction)
    query = query.where(PropertyTransaction.city_norm == city_norm)
    if street_norms is not None:
        if not street_norms:
            return 0
        query = query.where(PropertyTransaction.street_norm.in_(list(street_norms)))
    if since is not None:
        query = query.where(PropertyTransaction.transaction_date >= since)
    query = query.where(PropertyTransaction.transaction_date <= (until or date.today()))
    result = await session.execute(query)
    return int(result.scalar() or 0)


async def has_sales_of_cities(
    session: AsyncSession,
    city_norms: Sequence[str],
    until: Optional[date] = None,
) -> bool:
    """True when the register holds a sale of one of the given cities.

    The question is whether the register can be read at all, so the read stops
    at the first row: it asks for the existence of a sale, not for the sales
    themselves. The bound is today, for the same reason the other reads carry
    it - a deed dated in the future is a typo, not a sale.
    """
    if not city_norms:
        return False
    query = (
        select(PropertyTransaction.id)
        .where(
            PropertyTransaction.city_norm.in_(list(city_norms)),
            PropertyTransaction.transaction_date <= (until or date.today()),
        )
        .limit(1)
    )
    result = await session.execute(query)
    return result.first() is not None


async def usable_sales_by_city_street(
    session: AsyncSession,
    city_norms: Sequence[str],
    since: Optional[date] = None,
    until: Optional[date] = None,
) -> dict[tuple[str, str], int]:
    """How many usable sales the register holds, per city and per street.

    A sale is usable when it carries a price and an area - the two things a
    price per square metre is computed from. The read is one grouped query over
    the cities that are asked about: the register holds the whole country, and
    a page cannot wait until all of it is counted.
    """
    query = select(
        PropertyTransaction.city_norm,
        PropertyTransaction.street_norm,
        func.count(),
    ).where(
        PropertyTransaction.city_norm.in_(city_norms),
        PropertyTransaction.price_brutto > 0,
        PropertyTransaction.area_sqm > 0,
        PropertyTransaction.transaction_date <= (until or date.today()),
    )
    if since is not None:
        query = query.where(PropertyTransaction.transaction_date >= since)
    query = query.group_by(PropertyTransaction.city_norm, PropertyTransaction.street_norm)
    result = await session.execute(query)
    return {(city, street): int(count) for city, street, count in result.all()}
