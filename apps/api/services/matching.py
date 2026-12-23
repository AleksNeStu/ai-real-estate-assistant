"""Which properties fit a client, and why.

A limit is a limit: a property that breaks one is never a match. One that breaks a
single limit by a little, or does not say whether it keeps one, is told apart - with
the limit and by how much - because that is what an agent asks a client about. No
model decides here: the same client and the same properties give the same list.
"""

from dataclasses import dataclass, field
from typing import Any, Iterable, Literal, Mapping, Optional

from core.text import fold
from db.schemas.clients import ClientWants

Why = Literal["over", "under", "no", "unstated", "currency"]

# How far over a limit is still worth a question to the client.
BEND = 0.10
BEND_ROOMS = 1


@dataclass(frozen=True)
class Miss:
    """A limit the property does not keep, or does not say that it keeps."""

    fact: str
    why: Why
    # By how much, in the unit of the fact.
    by: Optional[float] = None


@dataclass
class Verdict:
    """What the property keeps, what it does not, and which wishes it grants."""

    fits: list[str] = field(default_factory=list)
    misses: list[Miss] = field(default_factory=list)
    wishes: list[str] = field(default_factory=list)

    @property
    def broken(self) -> int:
        return sum(miss.why not in ("unstated", "currency") for miss in self.misses)

    @property
    def is_match(self) -> bool:
        return not self.misses


def _is_one_of(value: Optional[str], names: Iterable[str]) -> bool:
    return fold(value or "").strip() in {fold(name).strip() for name in names}


class _TooFar(Exception):
    """The property is nothing to talk about."""


def _within(
    verdict: Verdict,
    fact: str,
    value: Optional[float],
    low: Optional[float],
    high: Optional[float],
    bend: Optional[float] = None,
) -> None:
    """Between the limits; or outside by no more than `bend`, else by a tenth of the limit."""
    if low is None and high is None:
        return
    if value is None:
        verdict.misses.append(Miss(fact, "unstated"))
        return
    for limit, by, why in ((low, (low or 0) - value, "under"), (high, value - (high or 0), "over")):
        if limit is None or by <= 0:
            continue
        if by > (limit * BEND if bend is None else bend):
            raise _TooFar
        verdict.misses.append(Miss(fact, why, round(by, 2)))  # type: ignore[arg-type]
        return
    verdict.fits.append(fact)


def judge(wants: ClientWants, facts: Mapping[str, Any]) -> Optional[Verdict]:
    """The property against what the client looks for. Nothing: it is out of the question."""
    try:
        return _judge(wants, facts)
    except _TooFar:
        return None


def _judge(wants: ClientWants, facts: Mapping[str, Any]) -> Verdict:
    verdict = Verdict()
    # Nobody who wants to rent in one city buys in another one.
    if facts.get("listing_type") != wants.listing_type.value:
        raise _TooFar
    if wants.cities:
        if not _is_one_of(facts.get("city"), wants.cities):
            raise _TooFar
        verdict.fits.append("city")

    district = facts.get("district")
    if wants.not_districts:
        if district is None:
            verdict.misses.append(Miss("district", "unstated"))
        elif _is_one_of(district, wants.not_districts):
            raise _TooFar
    if wants.property_types:
        kind = facts.get("property_type")
        # A sheet that does not say what a property is brings it in as "other".
        if kind in (None, "other") and "other" not in wants.property_types:
            verdict.misses.append(Miss("property_type", "unstated"))
        elif kind not in {wanted.value for wanted in wants.property_types}:
            raise _TooFar
        else:
            verdict.fits.append("property_type")

    price = facts.get("price")
    if (
        wants.max_price is not None
        and price is not None
        and facts.get("currency") != wants.currency
    ):
        verdict.misses.append(Miss("price", "currency"))
    else:
        _within(verdict, "price", price, None, wants.max_price)
    _within(verdict, "area_sqm", facts.get("area_sqm"), wants.min_area, wants.max_area)
    _within(verdict, "rooms", facts.get("rooms"), wants.min_rooms, wants.max_rooms, BEND_ROOMS)

    for amenity in wants.must:
        has = facts.get(amenity)
        if has:
            verdict.fits.append(amenity)
        else:
            verdict.misses.append(Miss(amenity, "unstated" if has is None else "no"))
    if verdict.broken > 1:
        raise _TooFar

    if wants.districts and _is_one_of(district, wants.districts):
        verdict.wishes.append("district")
    verdict.wishes += [amenity for amenity in wants.nice if facts.get(amenity)]
    return verdict


def ranked(
    wants: ClientWants, properties: Iterable[tuple[str, Mapping[str, Any]]]
) -> list[tuple[str, Verdict]]:
    """The matches first, then the near ones. Each part starts with what suits best.

    Among equals the one that costs less comes first, and the id settles the rest.
    """
    found = []
    for key, facts in properties:
        verdict = judge(wants, facts)
        if verdict is not None:
            price = facts.get("price")
            order = (
                verdict.broken,
                len(verdict.misses),
                -len(verdict.wishes),
                float("inf") if price is None else price,
                key,
            )
            found.append((order, key, verdict))
    return [(key, verdict) for _, key, verdict in sorted(found, key=lambda one: one[0])]
