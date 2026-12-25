"""Which places have a page of register prices: the cities, the towns and the counties.

The eight cities of `data.places` have one as soon as the register holds a sale there, and
they alone have districts. Any other town or county gets one when enough flats were resold
there in two years, and it goes when they no longer are: a median of a dozen sales is not
worth a page. A county whose sales are nearly all of one town with a page gets none, because
it would repeat that page.
"""

import asyncio
import statistics
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Any, Iterable, Optional
from weakref import WeakKeyDictionary

from sqlalchemy.ext.asyncio import AsyncSession

from data.places import PLACES, District, place_slug
from data.rcn.counties import NAMES, city_of, county_name
from data.rcn.rcn_client import RCN_VOIVODESHIPS
from data.rcn.rcn_models import RCNTransaction, normalize_text
from db.property_transaction_repo import (
    TownResales,
    TownSales,
    resales_by_town,
    sales_of_a_place,
    usable_sales_by_city_street,
)
from services.rcn_valuation import (
    LOW_CONFIDENCE_SAMPLE,
    SECONDARY_MARKET,
    PlaceFigures,
    place_figures,
)
from services.register_towns import towns_of

WINDOW_DAYS = 2 * 365

ENOUGH_FOR_A_PAGE = 100
ONE_TOWN_SHARE = 0.8

CITY = "city"
COUNTY = "county"

# The register changes once a week, and counting all of it takes seconds.
KEPT_SECONDS = 6 * 3600

_SMALL_WORDS = {"nad", "pod", "przy", "koło", "k.", "w", "i", "na"}


@dataclass(frozen=True)
class PricedPlace:
    """A place with a page: how it is called, and which sales are its own."""

    name: str
    slug: str
    kind: str
    region: str
    sales: int
    # The county that files the sales.
    county: str
    last_sale: Optional[date] = None
    # What the sales are found by: the names of the town as they are filed, the counties, or both.
    names: tuple[str, ...] = ()
    counties: tuple[str, ...] = ()
    districts: tuple[District, ...] = ()


def since() -> date:
    """The first day the pages count."""
    return date.today() - timedelta(days=WINDOW_DAYS)


def town_name(written: str) -> str:
    """The name of a town as a page writes it: "ŚRODA WIELKOPOLSKA" is Środa Wielkopolska."""
    words = []
    for at, word in enumerate(written.split()):
        low = word.lower()
        if at and low in _SMALL_WORDS:
            words.append(low)
        else:
            words.append("-".join(part[:1].upper() + part[1:] for part in low.split("-")))
    return " ".join(words)


def _county_slugs() -> dict[str, str]:
    """The link of every county. Several share a name, and those say their voivodeship too."""
    called = Counter(county_name(code) for code in NAMES if not city_of(code))
    slugs = {}
    for code in NAMES:
        name = county_name(code)
        if not name or city_of(code):
            continue
        region = f" {RCN_VOIVODESHIPS[code[:2]]}" if called[name] > 1 else ""
        slugs[code] = place_slug(f"powiat {name}{region}")
    return slugs


COUNTY_SLUGS = _county_slugs()


def _region(code: str) -> str:
    return RCN_VOIVODESHIPS.get(code[:2], "")


def _is_the_city(row: TownResales) -> bool:
    """Whether the sales are of the city the code stands for.

    The office of a city may file the towns around it too, under the code of the city.
    """
    city = city_of(row.teryt)
    return bool(city) and row.city_norm.removeprefix("M. ") == normalize_text(city)


def _cities(rows: Iterable[TownResales]) -> list[PricedPlace]:
    """The cities that are counties, however their name is written."""
    by_code: dict[str, list[TownResales]] = defaultdict(list)
    for row in rows:
        by_code[row.teryt].append(row)

    found = []
    for code, parts in by_code.items():
        name = city_of(code)
        sales = sum(part.sales for part in parts)
        if not name or sales < ENOUGH_FOR_A_PAGE:
            continue
        found.append(
            PricedPlace(
                name=name,
                slug=place_slug(name),
                kind=CITY,
                region=_region(code),
                sales=sales,
                county=code[:4],
                last_sale=max(part.last_sale for part in parts),
                names=tuple(part.city_norm for part in parts),
                counties=(code,),
            )
        )
    return found


def _towns(rows: Iterable[TownResales], cities: Iterable[PricedPlace]) -> list[PricedPlace]:
    """The other towns.

    Where two of them have one name, the links of both say the county: a link that belonged
    to the bigger one would lead to the other town as soon as that sold more.
    """
    by_name: dict[str, list[TownResales]] = defaultdict(list)
    for row in rows:
        by_name[row.city_norm].append(row)

    found = []
    for city_norm, parts in by_name.items():
        if sum(part.sales for part in parts) < ENOUGH_FOR_A_PAGE:
            continue
        for town in towns_of(TownSales(p.teryt, p.sales, p.x, p.y) for p in parts):
            if town.sales < ENOUGH_FOR_A_PAGE:
                continue
            own = [part for part in parts if part.teryt in town.counties]
            name = town_name(max(own, key=lambda part: part.sales).city)
            found.append(
                PricedPlace(
                    name=name,
                    slug=place_slug(name),
                    kind=CITY,
                    region=_region(town.county),
                    sales=town.sales,
                    county=town.county,
                    last_sale=max(part.last_sale for part in own),
                    names=(city_norm,),
                    counties=town.counties,
                )
            )

    called = Counter(place.slug for place in found)
    called.update(place.slug for place in cities)
    return [
        replace(place, slug=place_slug(f"{place.slug} {county_name(place.county)}"))
        if called[place.slug] > 1
        else place
        for place in found
    ]


def _counties(rows: Iterable[TownResales]) -> list[PricedPlace]:
    """The counties that are more than one city, with enough resales."""
    by_code: dict[str, list[TownResales]] = defaultdict(list)
    for row in rows:
        by_code[row.teryt[:4]].append(row)

    found = []
    for code, parts in by_code.items():
        sales = sum(part.sales for part in parts)
        slug = COUNTY_SLUGS.get(code)
        if not slug or sales < ENOUGH_FOR_A_PAGE:
            continue
        main_town = max(part.sales for part in parts)
        if main_town >= ENOUGH_FOR_A_PAGE and main_town > sales * ONE_TOWN_SHARE:
            continue
        found.append(
            PricedPlace(
                name=county_name(code) or code,
                slug=slug,
                kind=COUNTY,
                region=_region(code),
                sales=sales,
                county=code,
                last_sale=max(part.last_sale for part in parts),
                counties=(code,),
            )
        )
    return found


async def read_places(session: AsyncSession) -> tuple[PricedPlace, ...]:
    """Every place with a page: the known cities, the other towns, the counties."""
    first_day = since()
    rows = await resales_by_town(session, SECONDARY_MARKET, first_day)
    norms = {normalize_text(place.register_city): place for place in PLACES}
    counts = await usable_sales_by_city_street(session, list(norms), since=first_day)

    known = []
    for city_norm, place in norms.items():
        streets = {street: n for (city, street), n in counts.items() if city == city_norm}
        if not sum(streets.values()):
            continue
        own = [row for row in rows if row.city_norm == city_norm]
        known.append(
            PricedPlace(
                name=place.name,
                slug=place_slug(place.name),
                kind=CITY,
                region=place.region,
                sales=sum(row.sales for row in own),
                last_sale=max((row.last_sale for row in own), default=None),
                names=(city_norm,),
                county=place.teryt,
                districts=tuple(
                    district
                    for district in place.districts
                    if any(streets.get(normalize_text(street)) for street in district.streets)
                ),
            )
        )
    others = [row for row in rows if row.city_norm not in norms]
    cities = _cities(row for row in others if _is_the_city(row))
    towns = _towns((row for row in others if not _is_the_city(row)), [*known, *cities])
    found = [*cities, *towns, *_counties(rows)]
    found.sort(key=lambda place: (place.kind == COUNTY, -place.sales, place.slug))
    return (*known, *found)


_kept: "WeakKeyDictionary[Any, tuple[float, date, tuple[PricedPlace, ...]]]" = WeakKeyDictionary()
# A lock belongs to the loop it was waited for in.
_reading: "WeakKeyDictionary[Any, asyncio.Lock]" = WeakKeyDictionary()


async def places_with_prices(session: AsyncSession) -> tuple[PricedPlace, ...]:
    """The same, read a few times a day. While it is read anew the last answer stands."""
    database = session.get_bind()
    reading = _reading.setdefault(asyncio.get_running_loop(), asyncio.Lock())

    def kept(stale_too: bool) -> Optional[tuple[PricedPlace, ...]]:
        at, day, places = _kept.get(database, (0.0, date.min, ()))
        fresh = day == date.today() and time.monotonic() - at < KEPT_SECONDS
        return places if places and (fresh or stale_too) else None

    if places := kept(stale_too=reading.locked()):
        return places
    async with reading:
        if places := kept(stale_too=False):
            return places
        # An empty register is not kept: its first load is under way, or yet to come.
        places = await read_places(session)
        _kept[database] = (time.monotonic(), date.today(), places)
        return places


# What the catalogue of listings calls a city, where that is another name.
_ALSO = {place_slug(place.seed_name): place_slug(place.name) for place in PLACES}


async def place_called(session: AsyncSession, slug: str) -> Optional[PricedPlace]:
    """The place a link stands for, when it has a page."""
    wanted = slug.strip().lower()
    wanted = _ALSO.get(wanted, wanted)
    return next((p for p in await places_with_prices(session) if p.slug == wanted), None)


def district_called(place: PricedPlace, slug: str) -> Optional[District]:
    """The district a link stands for, when the register has a sale on its streets."""
    wanted = slug.strip().lower()
    return next((d for d in place.districts if place_slug(d.name) == wanted), None)


@dataclass(frozen=True)
class TownOfACounty:
    """One town in the page of its county, with a link when it has a page."""

    name: str
    slug: str
    median_price_per_sqm: float
    sales: int


def _towns_of_a_county(
    sales: Iterable[RCNTransaction], places: Iterable[PricedPlace], county: str
) -> list[TownOfACounty]:
    """What a square metre costs town by town, the one with the most resales first."""
    linked = {
        name: place.slug
        for place in places
        if place.kind == CITY and county in place.counties
        for name in place.names
    }
    by_name: dict[str, list[RCNTransaction]] = defaultdict(list)
    for sale in sales:
        if sale.market == SECONDARY_MARKET and sale.price_per_sqm > 0:
            by_name[normalize_text(sale.address.city)].append(sale)
    towns = [
        TownOfACounty(
            name=town_name(own[0].address.city),
            slug=linked.get(city_norm, ""),
            median_price_per_sqm=statistics.median(sale.price_per_sqm for sale in own),
            sales=len(own),
        )
        for city_norm, own in by_name.items()
        if len(own) >= LOW_CONFIDENCE_SAMPLE
    ]
    return sorted(towns, key=lambda town: (-town.sales, town.name))


@dataclass(frozen=True)
class PlacePage:
    """Everything the page of a place says."""

    figures: PlaceFigures
    # Of a county.
    towns: list[TownOfACounty]
    # Of a town: the county it lies in, when that has a page of its own.
    county: Optional[PricedPlace]


async def page_of(
    session: AsyncSession, place: PricedPlace, district: Optional[District] = None
) -> PlacePage:
    """Read the sales of a place, or of one district of it, and measure them.

    The register knows streets, not districts: a district's sales are the ones on the
    streets it stands on.
    """
    sales = await sales_of_a_place(
        session,
        since(),
        names=place.names,
        counties=place.counties,
        street_norms=[normalize_text(s) for s in district.streets] if district else None,
    )
    places = await places_with_prices(session)

    def measure() -> PlacePage:
        area = f"{district.name}, {place.name}" if district else place.name
        if place.kind == COUNTY:
            return PlacePage(
                figures=place_figures(sales, f"powiat {place.name}"),
                towns=_towns_of_a_county(sales, places, place.county),
                county=None,
            )
        return PlacePage(
            figures=place_figures(sales, area),
            towns=[],
            county=next((p for p in places if p.kind == COUNTY and p.county == place.county), None),
        )

    return await asyncio.to_thread(measure)
