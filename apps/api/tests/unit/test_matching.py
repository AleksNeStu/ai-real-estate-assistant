"""Which properties fit a client: a golden set of buyers and listings."""

from typing import Any

import pytest
from pydantic import ValidationError

from db.schemas.clients import ClientWants
from services.matching import judge, ranked


def _flat(price: Any = 500_000, area: Any = 50, rooms: Any = 2, **more: Any) -> dict[str, Any]:
    return {
        "listing_type": "sale",
        "property_type": "apartment",
        "city": "Kraków",
        "price": price,
        "currency": "PLN",
        "area_sqm": area,
        "rooms": rooms,
        **more,
    }


LISTINGS = {
    "kazimierz": _flat(620_000, 54, 3, district="Kazimierz", has_balcony=True, has_elevator=True),
    "podgorze": _flat(580_000, 48, 2, district="Podgórze", has_balcony=True, has_elevator=False),
    "krowodrza": _flat(700_000, 60, 3, district="Krowodrza", has_elevator=True, has_garage=True),
    "nowa-huta": _flat(430_000, 52, 3, district="Nowa Huta", has_balcony=True),
    "big": _flat(990_000, 110, 5, district="Kazimierz", has_garage=True, has_elevator=True),
    "no-price": _flat(None, 55, 3, district="Podgórze", has_elevator=True),
    "in-euro": _flat(140_000, 55, 3, district="Podgórze", currency="EUR", has_elevator=True),
    "unsaid": _flat(600_000, 55, 3, property_type="other"),
    "house": _flat(690_000, 120, 5, property_type="house", has_garden=True),
    "warsaw": _flat(610_000, 50, 3, city="Warszawa", has_elevator=True),
    "rent": _flat(3_200, 45, 2, listing_type="rent", district="Kazimierz", is_furnished=True),
    "rent-far": _flat(3_900, 45, 2, listing_type="rent", district="Podgórze"),
}

# Who looks, the matches in order, and the near ones in order.
GOLDEN: list[tuple[str, dict[str, Any], list[str], list[str]]] = [
    (
        "a couple with a limit and a wish",
        {
            "cities": ["krakow"],
            "property_types": ["apartment"],
            "max_price": 650_000,
            "min_rooms": 3,
            "districts": ["Kazimierz"],
        },
        ["kazimierz", "nowa-huta"],
        ["in-euro", "unsaid", "no-price", "podgorze", "krowodrza"],
    ),
    (
        "somebody who needs an elevator",
        {
            "cities": ["Kraków"],
            "property_types": ["apartment"],
            "max_price": 700_000,
            "must": ["has_elevator"],
            "nice": ["has_garage"],
        },
        ["krowodrza", "kazimierz"],
        ["in-euro", "nowa-huta", "no-price", "unsaid", "podgorze"],
    ),
    (
        "a family that ruled a district out",
        {"cities": ["Kraków"], "min_area": 100, "not_districts": ["kazimierz"]},
        [],
        ["house"],
    ),
    (
        "somebody who rents",
        {"listing_type": "rent", "max_price": 3_500, "nice": ["is_furnished"]},
        ["rent"],
        [],
    ),
    (
        "somebody who said two cities",
        {"cities": ["Warszawa", "Gdańsk"], "max_price": 600_000},
        [],
        ["warsaw"],
    ),
]


@pytest.mark.parametrize(
    "wants, matches, near", [case[1:] for case in GOLDEN], ids=[c[0] for c in GOLDEN]
)
def test_the_golden_set(wants, matches, near):
    found = ranked(ClientWants(**wants), LISTINGS.items())

    assert [key for key, verdict in found if verdict.is_match] == matches
    assert [key for key, verdict in found if not verdict.is_match] == near


def _keeps_every_limit(wants: ClientWants, facts: dict[str, Any]) -> bool:
    """The same rule in the plainest words, to hold the other one against."""
    districts = {name.lower() for name in wants.not_districts}
    return (
        facts["listing_type"] == wants.listing_type.value
        and (wants.max_price is None or (facts["price"] or 1e12) <= wants.max_price)
        and (wants.max_price is None or facts["currency"] == wants.currency)
        and (wants.min_rooms is None or facts["rooms"] >= wants.min_rooms)
        and (wants.min_area is None or facts["area_sqm"] >= wants.min_area)
        and (facts.get("district") or "").lower() not in districts
        and all(facts.get(amenity) for amenity in wants.must)
    )


@pytest.mark.parametrize("wants", [case[1] for case in GOLDEN], ids=[case[0] for case in GOLDEN])
def test_no_match_breaks_a_limit(wants):
    looked_for = ClientWants(**wants)

    for key, verdict in ranked(looked_for, LISTINGS.items()):
        assert verdict.is_match == _keeps_every_limit(looked_for, LISTINGS[key]) or (
            not verdict.is_match and verdict.misses
        )
        assert verdict.broken <= 1


def _misses(wants: dict[str, Any], **facts: Any) -> Any:
    verdict = judge(ClientWants(**wants), {**_flat(), **facts})
    return verdict and [(miss.fact, miss.why, miss.by) for miss in verdict.misses]


def test_a_near_one_says_what_it_misses_and_by_how_much():
    assert _misses({"max_price": 480_000}) == [("price", "over", 20_000)]
    assert _misses({"min_area": 55}) == [("area_sqm", "under", 5)]
    assert _misses({"max_area": 48}) == [("area_sqm", "over", 2)]
    assert _misses({"min_rooms": 3}) == [("rooms", "under", 1)]
    assert _misses({"must": ["has_balcony"]}, has_balcony=False) == [("has_balcony", "no", None)]


def test_what_a_listing_does_not_say_is_a_question_and_not_a_match():
    assert _misses({"max_price": 480_000}, price=None) == [("price", "unstated", None)]
    assert _misses({"max_price": 480_000}, currency="EUR") == [("price", "currency", None)]
    assert _misses({"must": ["has_balcony"]}) == [("has_balcony", "unstated", None)]
    assert _misses({"not_districts": ["Podgórze"]}) == [("district", "unstated", None)]


@pytest.mark.parametrize(
    "wants",
    [
        {"max_price": 450_000},
        {"min_area": 60},
        {"min_rooms": 4},
        {"max_price": 480_000, "min_rooms": 3},
        {"cities": ["Łódź"]},
        {"property_types": ["house"]},
        {"listing_type": "rent"},
    ],
)
def test_what_is_far_from_the_limits_is_not_shown(wants):
    assert _misses(wants) is None


def test_the_reasons_name_the_limits_and_the_wishes():
    verdict = judge(
        ClientWants(
            cities=["Krakow"],
            property_types=["apartment"],
            max_price=650_000,
            min_rooms=2,
            must=["has_elevator"],
            nice=["has_balcony", "has_garage"],
            districts=["kazimierz"],
        ),
        LISTINGS["kazimierz"],
    )

    assert verdict is not None
    assert verdict.fits == ["city", "property_type", "price", "rooms", "has_elevator"]
    assert verdict.wishes == ["district", "has_balcony"]


def test_limits_nothing_can_keep_are_refused():
    for wants in ({"min_area": 60, "max_area": 50}, {"min_rooms": 4, "max_rooms": 3}, {"x": 1}):
        with pytest.raises(ValidationError):
            ClientWants(**wants)
    assert ClientWants(must=["has_garage"], nice=["has_garage"]).nice == []
