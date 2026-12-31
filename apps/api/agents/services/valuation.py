"""Valuation: what a flat is worth, and what the number rests on.

Two providers answer the same question. The simple one multiplies the area by
the catalogue's own price per square metre. The RCN one compares the flat
with the prices people actually paid for neighbouring flats, as the official
register records them — and says how many sales the comparison stands on,
which period they cover and which area they came from.
"""

import logging
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Protocol, Sequence, runtime_checkable

from sqlalchemy.ext.asyncio import AsyncSession

from services.rcn_valuation import MarketTrend

logger = logging.getLogger(__name__)


@runtime_checkable
class ValuationProvider(Protocol):
    def estimate_value(self, property_data: Dict[str, Any]) -> float: ...


class SimpleValuationProvider:
    def estimate_value(self, property_data: Dict[str, Any]) -> float:
        area = float(property_data.get("area", 0) or 0)
        price_per_sqm = float(property_data.get("price_per_sqm", 0) or 0)
        value = area * price_per_sqm
        return float(value)


@dataclass
class ValuationOutcome:
    """A valuation and the evidence under it.

    A number without the evidence is not an answer, so the outcome always
    carries the sample, the period and the area it came from.
    """

    estimated_value: Optional[float] = None
    low: Optional[float] = None
    high: Optional[float] = None
    price_per_sqm_median: Optional[float] = None
    sample_size: int = 0
    comparison_area: str = ""
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    confidence: str = "low"
    notes: List[str] = field(default_factory=list)
    comparables: List[Dict[str, Any]] = field(default_factory=list)
    source: str = "simple"
    currency: str = "PLN"


@dataclass(frozen=True)
class RegisterContext:
    """What the official register says about a place, in one read.

    The forecast needs two things from the register: what a square metre costs
    there, and how that moved. Both are measured from the same sales, so both
    come from one read.
    """

    median_price_per_sqm: Optional[float] = None
    trend: Optional[MarketTrend] = None
    sample_size: int = 0
    comparison_area: str = ""
    period_start: Optional[date] = None
    period_end: Optional[date] = None

    @property
    def has_data(self) -> bool:
        return self.sample_size > 0


# A busy city registers tens of thousands of sales in a couple of years, so
# the comparison is bounded. The bound limits the evidence, never the honesty
# about it: the result always says how much evidence there was.
STREET_LIMIT = 2000
CITY_LIMIT = 5000


class RcnValuationProvider:
    """Values a flat from the prices people actually paid.

    The register is downloaded and ingested by a separate job; this provider
    only ever reads what is stored, so an answer never waits for a download.
    """

    def __init__(self, session: AsyncSession):
        self._session = session

    async def _district_streets(self, city: str, district: str) -> Optional[tuple[str, List[str]]]:
        """The district's name and its streets, when the place knows the district."""
        from data.places import find_district, find_place
        from data.rcn.rcn_models import normalize_text

        place = find_place(city) if district else None
        entry = find_district(place, district) if place is not None else None
        if place is None or entry is None:
            return None
        return f"{entry.name}, {place.name}", [normalize_text(s) for s in entry.streets]

    async def _town(self, city: str) -> tuple[Sequence[str], Optional[str]]:
        """The counties of the town, and which town it is when others have its name."""
        from data.rcn.rcn_models import normalize_text
        from db.property_transaction_repo import towns_called
        from services.register_towns import WORTH_ASKING, towns_of, where

        towns = towns_of(await towns_called(self._session, normalize_text(city)))
        if not towns:
            return (), None
        if len(towns) == 1 or towns[1].sales < WORTH_ASKING:
            return towns[0].counties, None
        county, voivodeship = where(towns[0].county)
        place = f"county {county}, voivodeship {voivodeship}" if county else voivodeship
        return (
            towns[0].counties,
            f"Several towns are called {city}. This is the one with the most sales: {place}.",
        )

    async def _register_street(self, city: str, street: str, counties: Sequence[str]) -> str:
        """The register's name for the street that was typed: "Banacha" is "STEFANA BANACHA".

        A name that could be several streets stays as typed, and finds none of them.
        """
        from data.rcn.rcn_models import normalize_text
        from db.property_transaction_repo import streets_of
        from services.deed_valuation import street_in_register

        if not street:
            return ""
        names = await streets_of(self._session, normalize_text(city), counties)
        found = street_in_register(street, names)
        return street if found in (None, normalize_text(street)) else found

    async def _transactions(
        self, city: str, street: str = "", district: str = "", counties: Sequence[str] = ()
    ) -> List[Any]:
        """The sales of a place: the street (or the district) first, the city when too thin."""
        from data.rcn.rcn_models import normalize_text
        from db.property_transaction_repo import transactions_for, transactions_for_streets
        from services.rcn_valuation import MAX_MONTHS, MIN_COMPARABLE_SAMPLE

        city_norm = normalize_text(city)
        street_norm = normalize_text(street) or None
        since = date.today() - timedelta(days=round(MAX_MONTHS * 30.44))

        district_streets = (
            await self._district_streets(city, district) if district and not street_norm else None
        )
        if district_streets is not None:
            # The register knows streets, not districts: a district's sales
            # are the sales on the streets it stands on.
            transactions = await transactions_for_streets(
                self._session, city_norm, district_streets[1], since=since, limit=STREET_LIMIT
            )
        else:
            transactions = await transactions_for(
                self._session,
                city_norm,
                street_norm,
                since=since,
                limit=STREET_LIMIT,
                counties=counties,
            )
        if len(transactions) < MIN_COMPARABLE_SAMPLE:
            # The street alone is too thin: the city is the wider comparison.
            wider = await transactions_for(
                self._session, city_norm, None, since=since, limit=CITY_LIMIT, counties=counties
            )
            seen = {t.external_id for t in transactions}
            transactions.extend(t for t in wider if t.external_id not in seen)
        return transactions

    async def outcome(self, property_data: Dict[str, Any]) -> ValuationOutcome:
        from services.rcn_valuation import (
            ValuationSubject,
            value_transactions,
        )

        city = str(property_data.get("city") or "").strip()
        street = str(property_data.get("street") or "").strip()
        district = str(property_data.get("district") or "").strip()
        from data.rcn.rcn_models import normalize_text

        if not city:
            return ValuationOutcome(source="rcn", notes=["The address does not name a city."])

        area = property_data.get("area_sqm", property_data.get("area"))
        rooms = property_data.get("rooms")
        counties, which = await self._town(city)
        typed, street = street, await self._register_street(city, street, counties)
        subject = ValuationSubject(
            city=city,
            street=street,
            area_sqm=float(area) if area else None,
            rooms=int(rooms) if rooms else None,
        )

        transactions = await self._transactions(city, street, district, counties)
        if street != typed:
            # The register's own spelling, with its Polish letters.
            street = next(
                (
                    t.address.street
                    for t in transactions
                    if normalize_text(t.address.street) == street
                ),
                street,
            )
            subject = replace(subject, street=street)

        result = value_transactions(transactions, subject)
        comparison_area = result.comparison_area
        if district and not street:
            named = await self._district_streets(city, district)
            if named is not None and transactions:
                comparison_area = named[0]

        return ValuationOutcome(
            estimated_value=result.estimate,
            low=result.low,
            high=result.high,
            price_per_sqm_median=result.price_per_sqm_median,
            sample_size=result.sample_size,
            comparison_area=comparison_area,
            period_start=result.period_start,
            period_end=result.period_end,
            confidence=result.confidence,
            notes=[
                *result.notes,
                *(
                    [f"The register calls this street {street}: its sales are the ones counted."]
                    if street != typed
                    else []
                ),
                *([which] if which else []),
            ],
            comparables=[
                {
                    "address": comparable.address,
                    "area_sqm": comparable.area_sqm,
                    "price": comparable.price,
                    "price_per_sqm": comparable.price_per_sqm,
                    "transaction_date": comparable.transaction_date.isoformat(),
                    "rooms": comparable.rooms,
                    "floor": comparable.floor,
                    "deed_reference": comparable.deed_reference,
                }
                for comparable in result.comparables
            ],
            source=result.source,
        )

    async def context(self, city: str, street: str = "") -> "RegisterContext":
        """What the register says about a place: its prices and their movement.

        The street is the comparison when it carries enough sales; the city is
        the fallback, and a measurement that cannot be made is left empty
        rather than filled with an assumption.
        """
        from services.rcn_valuation import (
            ValuationSubject,
            appreciation_from_transactions,
            select_comparables,
            value_transactions,
        )

        counties, _which = await self._town(city)
        street = await self._register_street(city, street, counties)
        transactions = await self._transactions(city, street, counties=counties)
        subject = ValuationSubject(city=city, street=street)
        result = value_transactions(transactions, subject)

        # The rate is measured on the comparison the estimate stands on, so
        # the two never describe different places. When that comparison is too
        # thin to carry a rate, the city is measured instead and named.
        selected, _notes = select_comparables(transactions, subject)
        trend = appreciation_from_transactions(selected, result.comparison_area)
        if trend is None:
            trend = appreciation_from_transactions(transactions, city)

        return RegisterContext(
            median_price_per_sqm=result.price_per_sqm_median,
            trend=trend,
            sample_size=result.sample_size,
            comparison_area=result.comparison_area,
            period_start=result.period_start,
            period_end=result.period_end,
        )


async def read_register_context(city: str, street: str = "") -> Optional[RegisterContext]:
    """Read the register for a place, in a session of its own.

    The caller may be synchronous code on a worker thread, so the session is
    opened here rather than passed in: a pooled connection belongs to the loop
    that opened it.
    """
    if not city.strip():
        return None
    from db.database import standalone_session

    async with standalone_session() as session:
        provider = RcnValuationProvider(session)
        return await provider.context(city, street)


def read_register_context_sync(city: str, street: str = "") -> Optional[RegisterContext]:
    """Read the register for a place from synchronous code.

    A register that cannot be read is not a reason to fail a forecast: the
    forecast then falls back to what it has and says so.
    """
    if not city.strip():
        return None
    from tools.async_bridge import run_detached

    try:
        return run_detached(read_register_context(city, street))
    except Exception as exc:  # pragma: no cover - the store may be absent
        logger.warning("The official price register could not be read: %s", exc)
        return None
