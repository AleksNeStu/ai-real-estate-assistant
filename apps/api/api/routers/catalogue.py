"""What the catalogue holds.

The landing page says how many properties, in how many cities, with how many
agents. Those numbers have to come from the catalogue itself: a page that
hardcodes them starts lying the moment the seed changes.

The catalogue is the vector store - that is where the properties the search
answers with actually live. The seeded demo writes them there, and so does the
ingestion pipeline. The JSON cache of the ingestion pipeline is read as a
fallback, for a deployment that has a catalogue file but no vector store yet.
"""

import asyncio
import statistics
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.dependencies import get_vector_store
from db.database import get_db
from db.models import AgentProfile
from db.schemas import (
    CatalogueStatsResponse,
    CityCount,
    CityPeriod,
    CityRentStats,
    CitySaleListing,
    CitySaleListingsResponse,
    CitySaleStats,
)
from utils.property_cache import load_collection

router = APIRouter(prefix="/catalogue", tags=["Catalogue"])

# How many documents the city and currency counts are read from. A catalogue
# bigger than this reports the true total and the counts of the sample.
_COUNT_SAMPLE_LIMIT = 20000


@dataclass
class CatalogueCounts:
    """What the catalogue holds.

    The numbers every surface that talks about the catalogue reads from one
    place: the landing, and the deployment's own panel.
    """

    total: int = 0
    cities: Counter[str] = field(default_factory=Counter)
    currencies: set[str] = field(default_factory=set)
    sources: Counter[str] = field(default_factory=Counter)
    recent_24h: int = 0
    city_prices: dict[str, CityCount] = field(default_factory=dict)


def _parse_timestamp(value: Any) -> Optional[datetime]:
    """Read a timestamp out of the catalogue's metadata, whatever it holds."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


# The register's rows are stamped with the day they were loaded, not the day
# of the deed: that stamp is not a date of the market and never dates it.
_REGISTER_SOURCE = "rcn"
# A listing's own date, in the order it is trusted.
_DATE_FIELDS = ("transaction_date", "listed_at")


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _listing_date(metadata: dict) -> Optional[date]:
    fields = list(_DATE_FIELDS)
    if metadata.get("source_platform") != _REGISTER_SOURCE:
        fields.append("scraped_at")
    for name in fields:
        value = metadata.get(name)
        if isinstance(value, date) and not isinstance(value, datetime):
            return value
        parsed = _parse_timestamp(value)
        if parsed is not None:
            return parsed.date()
    return None


def city_price_stats(metadatas: list[Any]) -> dict[str, CityCount]:
    """What each city's listings cost: sales and rents apart, medians, not means.

    A city's prices are read in its most common currency only - two
    currencies in one median would be a number that means nothing. A rent is
    a listing of type "rent"; rooms and subleases are not mixed into it.
    """
    rows: dict[str, list[dict]] = defaultdict(list)
    for metadata in metadatas:
        if isinstance(metadata, dict) and metadata.get("city"):
            rows[str(metadata["city"])].append(metadata)

    result: dict[str, CityCount] = {}
    for city, city_rows in rows.items():
        currencies = Counter(str(r["currency"]) for r in city_rows if r.get("currency"))
        currency = currencies.most_common(1)[0][0] if currencies else None
        priced = [r for r in city_rows if currency is None or str(r.get("currency")) == currency]

        sale_prices: list[float] = []
        sale_per_sqm: list[float] = []
        rents: list[float] = []
        for row in priced:
            kind = getattr(row.get("listing_type"), "value", row.get("listing_type"))
            price = _number(row.get("price"))
            if price is None:
                continue
            if kind == "sale":
                sale_prices.append(price)
                per_sqm = _number(row.get("price_per_sqm"))
                area = _number(row.get("area_sqm"))
                if per_sqm is None and area is not None:
                    per_sqm = price / area
                if per_sqm is not None:
                    sale_per_sqm.append(per_sqm)
            elif kind == "rent":
                rents.append(price)

        dates = [d for d in (_listing_date(r) for r in city_rows) if d is not None]
        result[city] = CityCount(
            name=city,
            count=len(city_rows),
            sale=(
                CitySaleStats(
                    count=len(sale_prices),
                    median_price=round(statistics.median(sale_prices), 2),
                    median_price_per_sqm=(
                        round(statistics.median(sale_per_sqm), 2) if sale_per_sqm else None
                    ),
                    min_price=min(sale_prices),
                    max_price=max(sale_prices),
                )
                if sale_prices
                else None
            ),
            rent=(
                CityRentStats(count=len(rents), median_rent=round(statistics.median(rents), 2))
                if rents
                else None
            ),
            currency=currency,
            period=CityPeriod(
                **{"from": min(dates) if dates else None, "to": max(dates) if dates else None}
            ),
        )
    return result


def count_catalogue(store: Any) -> CatalogueCounts:
    """What the catalogue holds: the total, the cities, the sources, the age.

    The numbers come from the vector store - the store the search answers
    with - so the landing and the deployment's own panel can never disagree
    about the catalogue.
    """
    vector_store = getattr(store, "vector_store", None) if store is not None else None
    collection = getattr(vector_store, "_collection", None) if vector_store else None
    if collection is None:
        return CatalogueCounts()

    total = int(collection.count())
    raw = collection.get(include=["metadatas"], limit=_COUNT_SAMPLE_LIMIT) or {}
    metadatas = raw.get("metadatas") or []

    cities: Counter[str] = Counter()
    currencies: set[str] = set()
    sources: Counter[str] = Counter()
    recent_24h = 0
    cutoff = datetime.now(UTC) - timedelta(hours=24)

    for metadata in metadatas:
        if not metadata:
            continue
        city = metadata.get("city")
        if city:
            cities[str(city)] += 1
        currency = metadata.get("currency")
        if currency:
            currencies.add(str(currency))
        source = metadata.get("source_platform")
        if source:
            sources[str(source)] += 1
        scraped_at = _parse_timestamp(metadata.get("scraped_at"))
        if scraped_at and scraped_at >= cutoff:
            recent_24h += 1

    return CatalogueCounts(
        total=total,
        cities=cities,
        currencies=currencies,
        sources=sources,
        recent_24h=recent_24h,
        city_prices=city_price_stats(metadatas),
    )


_CITY_NAMES_TTL_SECONDS = 300.0
_city_names_cache: dict[int, tuple[float, list[str]]] = {}


def catalogue_city_names(store: Any) -> list[str]:
    """The cities the catalogue holds, as the catalogue spells them.

    The search reads the place out of a query against this list. Reading the
    catalogue is not free, so the answer is kept for a few minutes per store.
    A store that cannot be read gives the catalogue file's cities, and an
    empty answer when there is neither.
    """
    key = id(store)
    now = time.monotonic()
    cached = _city_names_cache.get(key)
    if cached and now - cached[0] < _CITY_NAMES_TTL_SECONDS:
        return cached[1]

    names: list[str] = []
    try:
        collection = getattr(getattr(store, "vector_store", None), "_collection", None)
        if collection is not None:
            raw = collection.get(include=["metadatas"], limit=_COUNT_SAMPLE_LIMIT)
            metadatas = raw.get("metadatas") if isinstance(raw, dict) else None
            if isinstance(metadatas, list):
                names = sorted(
                    {str(md["city"]) for md in metadatas if isinstance(md, dict) and md.get("city")}
                )
    except Exception:  # noqa: BLE001 - a missing vocabulary must not fail a search
        names = []
    if not names:
        _, cities, _ = _count_from_cache()
        names = sorted(cities)

    _city_names_cache[key] = (now, names)
    return names


def _count_from_cache() -> tuple[int, Counter[str], set[str]]:
    """The total, the cities and the currencies of the catalogue file."""
    counts = _counts_from_cache()
    return counts.total, counts.cities, counts.currencies


def _counts_from_cache() -> CatalogueCounts:
    """What the catalogue file holds, for a deployment without a vector store."""
    collection = load_collection()
    properties = list(collection.properties) if collection else []
    cities: Counter[str] = Counter(prop.city for prop in properties if prop.city)
    currencies: set[str] = set(str(prop.currency) for prop in properties if prop.currency)
    return CatalogueCounts(
        total=len(properties),
        cities=cities,
        currencies=currencies,
        city_prices=city_price_stats([prop.model_dump(mode="json") for prop in properties]),
    )


_CITY_FOLD = str.maketrans(
    {
        "ł": "l",
        "ó": "o",
        "ą": "a",
        "ć": "c",
        "ę": "e",
        "ń": "n",
        "ś": "s",
        "ź": "z",
        "ż": "z",
    }
)


def city_key(name: str) -> str:
    """The name of a city in a form two spellings can be compared by."""
    return name.lower().strip().translate(_CITY_FOLD)


def _optional_number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _city_sale_listings(store: Any, city: str) -> CitySaleListingsResponse:
    """The sale listings of one city in the city's own currency, cheapest first."""
    wanted = city_key(city)
    rows: list[tuple[str, dict]] = []

    collection = getattr(getattr(store, "vector_store", None), "_collection", None)
    if collection is not None:
        raw = collection.get(include=["metadatas"], limit=_COUNT_SAMPLE_LIMIT) or {}
        metadatas = raw.get("metadatas") or []
        ids = raw.get("ids") or []
        for index, metadata in enumerate(metadatas):
            if not isinstance(metadata, dict):
                continue
            row_city = metadata.get("city")
            if not row_city or city_key(str(row_city)) != wanted:
                continue
            row_id = str(metadata.get("id") or (ids[index] if index < len(ids) else ""))
            rows.append((row_id, metadata))
    else:
        counts = _counts_from_cache()
        if counts.total == 0:
            return CitySaleListingsResponse(city=city, currency=None, listings=[])
        loaded = _load_cache_rows()
        for index, metadata in enumerate(loaded):
            row_city = metadata.get("city")
            if not row_city or city_key(str(row_city)) != wanted:
                continue
            row_id = str(metadata.get("id") or f"cache-{index}")
            rows.append((row_id, metadata))

    if not rows:
        return CitySaleListingsResponse(city=city, currency=None, listings=[])

    currencies = Counter(str(r["currency"]) for _, r in rows if r.get("currency"))
    currency = currencies.most_common(1)[0][0] if currencies else None
    display_city = str(rows[0][1].get("city") or city)

    listings: list[CitySaleListing] = []
    for row_id, metadata in rows:
        if currency is not None and str(metadata.get("currency")) != currency:
            continue
        kind = getattr(metadata.get("listing_type"), "value", metadata.get("listing_type"))
        if kind != "sale":
            continue
        price = _number(metadata.get("price"))
        if price is None:
            continue
        listings.append(
            CitySaleListing(
                id=row_id,
                title=metadata.get("title") or None,
                price=price,
                currency=metadata.get("currency"),
                area_sqm=_optional_number(metadata.get("area_sqm")),
                rooms=_optional_number(metadata.get("rooms")),
                district=metadata.get("district") or None,
                property_type=(
                    getattr(metadata.get("property_type"), "value", metadata.get("property_type"))
                    or None
                ),
                lat=_optional_number(metadata.get("lat")),
                lon=_optional_number(metadata.get("lon")),
            )
        )

    listings.sort(key=lambda listing: listing.price)
    return CitySaleListingsResponse(city=display_city, currency=currency, listings=listings)


def _load_cache_rows() -> list[dict]:
    collection = load_collection()
    properties = list(collection.properties) if collection else []
    return [prop.model_dump(mode="json") for prop in properties]


@router.get(
    "/cities/{city}/sales",
    response_model=CitySaleListingsResponse,
    summary="The sale listings of one city",
    description=(
        "The sale listings of one city in the city's own currency, cheapest "
        "first. The city overview's price-range control filters this list so "
        "the counts, the median and the map follow the chosen range."
    ),
)
async def catalogue_city_sales(
    city: str,
    store: Optional[Any] = Depends(get_vector_store),
) -> CitySaleListingsResponse:
    """The sale listings behind the city overview's price-range control."""
    return await asyncio.to_thread(_city_sale_listings, store, city)


@router.get(
    "/stats",
    response_model=CatalogueStatsResponse,
    summary="What the catalogue holds",
    description=(
        "The live numbers of the catalogue: the properties, the cities they "
        "are in, the agents and the currencies. An empty catalogue answers "
        "with zeros rather than an error."
    ),
)
async def catalogue_stats(
    session: AsyncSession = Depends(get_db),
    store: Optional[Any] = Depends(get_vector_store),
) -> CatalogueStatsResponse:
    """The numbers the landing shows."""
    # The vector store is a blocking client: it is read off the event loop.
    counts = await asyncio.to_thread(count_catalogue, store)
    if counts.total == 0:
        counts = await asyncio.to_thread(_counts_from_cache)

    agents: Optional[int] = await session.scalar(select(func.count()).select_from(AgentProfile))

    return CatalogueStatsResponse(
        total=counts.total,
        agents=int(agents or 0),
        cities=[
            counts.city_prices.get(name) or CityCount(name=name, count=count)
            for name, count in sorted(counts.cities.items(), key=lambda item: (-item[1], item[0]))
        ],
        currencies=sorted(counts.currencies),
    )
