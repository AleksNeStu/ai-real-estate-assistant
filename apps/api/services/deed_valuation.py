"""What a flat is worth, from deeds anybody can check.

The estimate is the middle price per square metre of the twenty registered sales most
like the flat, times its area. Nothing else goes into it: no model and no weights, so
whoever has the list of deeds gets the same number with a pencil. The way of choosing
them was measured on the register itself; `services/deed_backtest.py` repeats that.
"""

import math
import re
import statistics
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any, Iterable, Literal, Mapping, Optional, Sequence

from data.rcn.rcn_models import RCNTransaction, normalize_text

Market = Literal["secondary", "primary", "any"]
MARKETS = {"rynekWtorny": "secondary", "rynekPierwotny": "primary"}

# How many deeds the estimate stands on, how few are too few, and how many are kept so
# that another one takes the place of one the agent leaves out.
USED = 20
ENOUGH = 8
KEPT = 40

# Beyond these a sale says nothing about this flat.
REACH_METRES = 5_000
AREA_BAND = 0.30
WINDOW_DAYS = 730

# What makes a sale as much less alike as the next thing: 400 metres, 15 % of the area,
# nine months. Measured, not guessed: see the backtest.
METRES, SHARE, DAYS = 400, 0.15, 270

# A price this far from the middle is a share of a flat, a gift, or a slip of the pen.
LEAST, MOST = 0.2, 4.0


@dataclass(frozen=True)
class Flat:
    """The flat that is valued."""

    city: str
    area_sqm: float
    street: str = ""
    number: str = ""
    market: Market = "secondary"


@dataclass(frozen=True)
class Deed:
    """A registered sale, as it is shown and kept."""

    id: str
    address: str
    sold_on: str
    area_sqm: float
    price: float
    price_per_sqm: float
    market: Optional[str] = None
    rooms: Optional[int] = None
    floor: Optional[int] = None
    # Metres in a straight line. Nothing: the register does not say where it is.
    distance: Optional[int] = None
    reference: str = ""


@dataclass(frozen=True)
class Worth:
    """The answer. Without enough deeds there are no numbers in it."""

    used: list[str]
    price_per_sqm: Optional[float] = None
    estimate: Optional[float] = None
    # Between these two is what eight of ten of the used deeds would make of the flat.
    low: Optional[float] = None
    high: Optional[float] = None
    first_day: Optional[str] = None
    last_day: Optional[str] = None
    farthest: Optional[int] = None


Point = tuple[float, float]


# What stands before a name: a person writes "os.", the register "OSIEDLE" or nothing.
_KINDS = frozenset(
    "UL ULICA AL ALEJA ALEJE OS OSIEDLE PL PLAC SKWER RONDO BULWAR GEN SW KS DR PROF".split()
)


def _words(street: str) -> frozenset[str]:
    words = re.findall(r"\w+", normalize_text(street))
    return frozenset(word for word in words if word not in _KINDS) or frozenset(words)


def street_in_register(typed: str, names: Iterable[str]) -> Optional[str]:
    """The name the register has for a street, or nothing when it could be several.

    "Zamoyskiego" is "JANA ZAMOYSKIEGO" there: every word that was typed is in the name,
    and the name with the fewest others is meant.
    """
    asked = _words(typed)
    if not asked:
        return None
    exact = normalize_text(typed)
    found: dict[int, set[str]] = {}
    for name in names:
        if name == exact:
            return name
        words = _words(name)
        if asked <= words:
            found.setdefault(len(words - asked), set()).add(name)
    closest = found[min(found)] if found else set()
    return next(iter(closest)) if len(closest) == 1 else None


def whereabouts(flat: Flat, sales: Iterable[RCNTransaction]) -> Optional[Point]:
    """Where the flat stands: at the sales of its house, or in the middle of its street."""
    street, number = normalize_text(flat.street), normalize_text(flat.number)
    if not street:
        return None
    there = [
        (sale.x, sale.y, normalize_text(sale.address.number))
        for sale in sales
        if sale.x is not None
        and sale.y is not None
        and normalize_text(sale.address.street) == street
    ]
    house = [place for place in there if number and place[2] == number]
    chosen = house or there
    if not chosen:
        return None
    return (
        statistics.median(place[0] for place in chosen),
        statistics.median(place[1] for place in chosen),
    )


def _likeness(metres: float, share: float, days: int) -> float:
    """How little alike a sale is. Nought is the same flat, sold today."""
    return metres / METRES + share / SHARE + days / DAYS


def _in_one_line(sale: RCNTransaction) -> str:
    place = sale.address
    house = " ".join(filter(None, (place.street, place.number)))
    return ", ".join(filter(None, (house, place.city)))


def most_alike(
    flat: Flat, sales: Iterable[RCNTransaction], on: date, at: Optional[Point]
) -> list[Deed]:
    """The sales most like the flat before that day, the most alike first.

    Without a place for the flat its whole city is as near as anything.
    """
    street = normalize_text(flat.street)
    since = on - timedelta(days=WINDOW_DAYS)
    found: list[tuple[float, str, Deed]] = []
    for sale in sales:
        share = abs(sale.area_sqm - flat.area_sqm) / flat.area_sqm
        if not since <= sale.transaction_date < on or share > AREA_BAND or sale.price <= 0:
            continue
        market = MARKETS.get(sale.market)
        if flat.market != "any" and market != flat.market:
            continue
        metres: Optional[float] = None
        if at is not None:
            if sale.x is not None and sale.y is not None:
                metres = math.hypot(sale.x - at[0], sale.y - at[1])
                if metres > REACH_METRES:
                    continue
            elif normalize_text(sale.address.street) != street:
                continue
        deed = Deed(
            id=sale.external_id,
            address=_in_one_line(sale),
            sold_on=sale.transaction_date.isoformat(),
            area_sqm=sale.area_sqm,
            price=sale.price,
            price_per_sqm=round(sale.price_per_sqm, 2),
            market=market,
            rooms=sale.rooms,
            floor=sale.floor,
            distance=None if metres is None else round(metres),
            reference=sale.deed_reference,
        )
        found.append(
            (_likeness(metres or 0, share, (on - sale.transaction_date).days), deed.id, deed)
        )
    if not found:
        return []
    middle = statistics.median(deed.price_per_sqm for _, _, deed in found)
    sound = [one for one in found if LEAST * middle <= one[2].price_per_sqm <= MOST * middle]
    return [deed for _, _, deed in sorted(sound, key=lambda one: one[:2])[:KEPT]]


def _part(ordered: Sequence[float], share: float) -> float:
    """The value below which this share of them lies, between two of them when it has to be."""
    place = share * (len(ordered) - 1)
    below = math.floor(place)
    above = min(below + 1, len(ordered) - 1)
    return ordered[below] + (ordered[above] - ordered[below]) * (place - below)


def worth(area_sqm: float, deeds: Sequence[Deed], left_out: Iterable[str] = ()) -> Worth:
    """The estimate from the first twenty deeds nobody left out."""
    without = set(left_out)
    used = [deed for deed in deeds if deed.id not in without][:USED]
    names = [deed.id for deed in used]
    if len(used) < ENOUGH:
        return Worth(used=names)
    prices = sorted(deed.price_per_sqm for deed in used)
    middle = statistics.median(prices)
    days = [deed.sold_on for deed in used]
    distances = [deed.distance for deed in used if deed.distance is not None]
    return Worth(
        used=names,
        price_per_sqm=round(middle, 2),
        estimate=round(middle * area_sqm),
        low=round(_part(prices, 0.1) * area_sqm),
        high=round(_part(prices, 0.9) * area_sqm),
        first_day=min(days),
        last_day=max(days),
        farthest=max(distances) if distances else None,
    )


def to_store(deeds: Iterable[Deed]) -> list[dict[str, Any]]:
    return [asdict(deed) for deed in deeds]


def from_store(rows: Iterable[Mapping[str, Any]]) -> list[Deed]:
    return [Deed(**row) for row in rows]
