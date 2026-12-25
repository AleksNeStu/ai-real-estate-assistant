"""Towns of one name are told apart, and a county without data says why."""

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from agents.services.valuation import RcnValuationProvider
from api.routers import deed_valuations as routes
from data.rcn.counties import city_of, county_name, without_town
from db.models import PropertyTransaction
from db.property_transaction_repo import TownSales
from db.repositories import UserRepository
from db.schemas.deed_valuations import DeedValuationCreate
from services.register_places import page_of, place_called
from services.register_towns import the_town, towns_of, where

TODAY = date.today()
# Dobra near Police and Dobra near Łobez, and how far they are from each other.
POLICE, LOBEZ = ("3211", 205_000.0, 640_000.0), ("3218", 262_000.0, 640_000.0)


def _sold(place: tuple[str, float, float], count: int, street: str, per_sqm: float) -> list[Any]:
    teryt, x, y = place
    return [
        PropertyTransaction(
            external_id=f"{teryt}-{street}-{i}",
            transaction_id=f"{teryt}-{i}",
            teryt=teryt,
            city="DOBRA",
            city_norm="DOBRA",
            street=street,
            street_norm=street,
            number=str(i),
            area_sqm=50,
            price_brutto=50 * per_sqm,
            transaction_date=TODAY - timedelta(days=20 + i),
            market_type="rynekWtorny",
            x_2180=x + i,
            y_2180=y,
        )
        for i in range(count)
    ]


@pytest.fixture
async def desk(db_session: AsyncSession) -> dict[str, Any]:
    agent = await UserRepository(db_session).create("anna@example.com", role="agent")
    db_session.add_all(_sold(POLICE, 20, "LESNA", 9_000) + _sold(LOBEZ, 12, "POLNA", 4_000))
    await db_session.flush()
    return {"agent": agent, "session": db_session}


async def _made(desk: dict[str, Any], **facts: Any) -> Any:
    body = DeedValuationCreate(**{"city": "Dobra", "area_sqm": 50, **facts})
    return await routes.create_valuation(body, **desk)


def test_a_town_two_counties_file_is_one_town() -> None:
    [town] = towns_of([TownSales("2804", 5, 1_000, 0), TownSales("2861", 90, 4_000, 0)])

    assert (town.counties, town.sales, town.county) == (("2861", "2804"), 95, "2861")


def test_towns_far_apart_are_two_and_a_place_nobody_knows_is_not_guessed() -> None:
    far = towns_of([TownSales("3211", 20, 0, 0), TownSales("3218", 12, 57_000, 0)])
    unknown = towns_of([TownSales("3211", 20, 0, 0), TownSales("3218", 12, None, None)])

    assert [t.county for t in far] == [t.county for t in unknown] == ["3211", "3218"]


def test_nobody_is_asked_about_a_town_with_a_sale_or_two() -> None:
    towns = towns_of([TownSales("3062", 3_133, 0, 0), TownSales("0804", 1, 200_000, 0)])

    assert the_town(towns) == towns[0]
    assert the_town(towns, "0804") == towns[1]
    assert the_town(towns, "9999") is None
    assert the_town([]) is None


async def test_the_agent_is_asked_which_town_it_is(desk: dict[str, Any]) -> None:
    with pytest.raises(HTTPException) as asked:
        await _made(desk)

    detail: Any = asked.value.detail
    assert detail["code"] == "which_town"
    assert detail["towns"] == [
        {
            "county": "3211",
            "county_name": "policki",
            "voivodeship": "zachodniopomorskie",
            "sales": 20,
        },
        {
            "county": "3218",
            "county_name": "łobeski",
            "voivodeship": "zachodniopomorskie",
            "sales": 12,
        },
    ]


async def test_the_answer_is_made_of_the_sales_of_that_town_alone(desk: dict[str, Any]) -> None:
    made = await _made(desk, county="3218")

    assert made.price_per_sqm == 4_000
    assert (made.county_name, made.voivodeship) == ("łobeski", "zachodniopomorskie")


async def test_a_street_only_one_of_them_has_is_the_answer(desk: dict[str, Any]) -> None:
    made = await _made(desk, street="Polna")

    assert made.located and made.price_per_sqm == 4_000


async def test_the_public_valuation_takes_one_town_and_says_which(desk: dict[str, Any]) -> None:
    outcome = await RcnValuationProvider(desk["session"]).outcome({"city": "Dobra", "area_sqm": 50})

    assert outcome.price_per_sqm_median == 9_000
    assert any("policki" in note for note in outcome.notes)


async def test_a_county_says_what_the_register_has_of_it(desk: dict[str, Any]) -> None:
    coverage = await routes.register_coverage(desk["session"])

    states = {county.code: county.state for county in coverage.counties}
    assert len(states) == 380
    assert (states["3211"], states["1202"], states["1261"]) == ("loaded", "no_town", "not_loaded")
    # One city, so its sales are of that city even without an address.
    assert states["1863"] == "not_loaded"


def test_a_city_that_is_a_county_is_not_called_one() -> None:
    assert where("1863") == (None, "podkarpackie")
    assert where("3218") == ("łobeski", "zachodniopomorskie")
    assert where("") == (None, None)


def test_the_names_of_the_counties() -> None:
    assert (county_name("1261"), county_name("126101_1")) == ("Kraków", "Kraków")
    assert (city_of("1863"), city_of("1202"), city_of("9999")) == ("Rzeszów", None, None)
    assert county_name("9999") is None
    assert len(without_town()) == 141


async def test_two_years_are_two_years(db_session: AsyncSession) -> None:
    """The window was counted in years while its name said months, so it was twenty-four."""
    rows = _sold(("1261", 500_000.0, 200_000.0), 2, "DLUGA", 9_000)
    for row, days in zip(rows, (30, 3 * 365), strict=True):
        row.city, row.city_norm = "KRAKÓW", "KRAKOW"
        row.transaction_date = TODAY - timedelta(days=days)
    db_session.add_all(rows)
    await db_session.flush()

    place = await place_called(db_session, "krakow")
    assert place is not None
    page = await page_of(db_session, place)

    assert page.figures.sample_size == 1
