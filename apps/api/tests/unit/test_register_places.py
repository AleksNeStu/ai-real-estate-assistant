"""Which places have a page of prices, and what the page is measured from."""

import asyncio
from datetime import date, timedelta
from itertools import count
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from data.rcn.rcn_models import normalize_text
from db.models import PropertyTransaction
from services import register_places
from services.rcn_valuation import MIN_GROUP
from services.register_places import (
    CITY,
    COUNTY,
    COUNTY_SLUGS,
    ENOUGH_FOR_A_PAGE,
    page_of,
    place_called,
    places_with_prices,
    town_name,
)

TODAY = date.today()
_number = count()


def sold(
    city: str,
    teryt: str,
    sales: int = ENOUGH_FOR_A_PAGE,
    *,
    at: tuple[float, float] = (560_000.0, 240_000.0),
    area: float = 50.0,
    per_sqm: float = 10_000.0,
    days_ago: int = 30,
    market: str = "rynekWtorny",
) -> list[PropertyTransaction]:
    """So many sales of one town."""
    return [
        PropertyTransaction(
            external_id=f"sale-{next(_number)}",
            teryt=teryt,
            city=city,
            city_norm=normalize_text(city),
            street="",
            street_norm="",
            area_sqm=area,
            price_brutto=area * per_sqm,
            transaction_date=TODAY - timedelta(days=days_ago),
            market_type=market,
            x_2180=at[0],
            y_2180=at[1],
        )
        for _ in range(sales)
    ]


async def store(session: AsyncSession, *groups: list[PropertyTransaction]) -> None:
    for group in groups:
        session.add_all(group)
    await session.commit()


async def links(session: AsyncSession) -> dict[str, str]:
    return {place.slug: place.kind for place in await places_with_prices(session)}


@pytest.mark.parametrize(
    ("written", "name"),
    [
        ("ŚRODA WIELKOPOLSKA", "Środa Wielkopolska"),
        ("Nakło Nad Notecią", "Nakło nad Notecią"),
        ("KĘDZIERZYN-KOŹLE", "Kędzierzyn-Koźle"),
        ("Łódź", "Łódź"),
    ],
)
def test_a_town_is_written_as_people_write_it(written: str, name: str) -> None:
    assert town_name(written) == name


def test_counties_of_one_name_have_links_of_their_own() -> None:
    assert COUNTY_SLUGS["1206"] == "powiat-krakowski"
    assert COUNTY_SLUGS["0218"] == "powiat-sredzki-dolnoslaskie"
    assert COUNTY_SLUGS["3025"] == "powiat-sredzki-wielkopolskie"
    assert "1261" not in COUNTY_SLUGS
    assert len(set(COUNTY_SLUGS.values())) == len(COUNTY_SLUGS) == 314


async def test_a_town_needs_enough_resales_of_two_years(db_session: AsyncSession) -> None:
    few = ENOUGH_FOR_A_PAGE - 1
    await store(
        db_session,
        sold("SKAWINA", "1206"),
        sold("ZIELONKI", "1206", few),
        # Neither an old sale nor a new building makes up for the one that is missing.
        sold("ZIELONKI", "1206", 1, days_ago=731),
        sold("ZIELONKI", "1206", 1, market="rynekPierwotny"),
    )
    assert await links(db_session) == {"skawina": CITY, "powiat-krakowski": COUNTY}


async def test_a_county_of_one_town_does_not_repeat_it(db_session: AsyncSession) -> None:
    await store(db_session, sold("SKAWINA", "1206", 170), sold("ZIELONKI", "1206", 30))
    assert await links(db_session) == {"skawina": CITY}


async def test_a_village_does_not_take_the_link_of_a_city(db_session: AsyncSession) -> None:
    await store(
        db_session,
        sold("KROSNO", "1861", 110),
        sold("KROSNO", "3021", 150, at=(350_000.0, 480_000.0)),
    )
    assert await links(db_session) == {"krosno-poznanski": CITY, "krosno": CITY}
    city = await place_called(db_session, "krosno")
    assert city is not None and city.region == "podkarpackie"


async def test_a_county_stands_in_for_a_town_without_a_page(db_session: AsyncSession) -> None:
    await store(
        db_session,
        sold("WĘGORZEWO", "2819", ENOUGH_FOR_A_PAGE - 3),
        sold("RADZIEJE", "2819", 22),
    )
    assert await links(db_session) == {"powiat-wegorzewski": COUNTY}


async def test_a_city_that_is_a_county_is_found_by_its_code(db_session: AsyncSession) -> None:
    """Its starost writes the name in two ways, and both are the one city."""
    await store(db_session, sold("M. GRUDZIĄDZ", "0462", 60), sold("GRUDZIĄDZ", "0462", 60))
    assert await links(db_session) == {"grudziadz": CITY}
    place = await place_called(db_session, "grudziadz")
    assert place is not None and place.name == "Grudziądz"
    assert (await page_of(db_session, place)).figures.sample_size == 120


async def test_the_office_of_a_city_files_the_towns_around_it(db_session: AsyncSession) -> None:
    await store(
        db_session,
        sold("Jelenia Góra", "0261", 200, per_sqm=8_000.0),
        sold("Szklarska Poręba", "0261", 120, per_sqm=12_000.0),
        sold("Karpacz", "0261", 20, per_sqm=9_000.0),
    )
    assert await links(db_session) == {"jelenia-gora": CITY, "szklarska-poreba": CITY}
    for slug, sales, price in (
        ("jelenia-gora", 200, 8_000.0),
        ("szklarska-poreba", 120, 12_000.0),
    ):
        place = await place_called(db_session, slug)
        assert place is not None
        figures = (await page_of(db_session, place)).figures
        assert (figures.sample_size, figures.median_price_per_sqm) == (sales, price)


async def test_two_towns_of_one_name_have_two_pages(db_session: AsyncSession) -> None:
    """Neither has the bare name: it would go to the other one when that sold more."""
    await store(
        db_session,
        sold("DOBRA", "3211", 150, per_sqm=12_000.0),
        sold("DOBRA", "3218", 110, at=(700_000.0, 600_000.0), per_sqm=5_000.0),
    )
    # Both counties sell in one town only, so neither has a page of its own.
    assert await links(db_session) == {"dobra-policki": CITY, "dobra-lobeski": CITY}
    for slug, price in (("dobra-policki", 12_000.0), ("dobra-lobeski", 5_000.0)):
        place = await place_called(db_session, slug)
        assert place is not None
        assert (await page_of(db_session, place)).figures.median_price_per_sqm == price


async def test_the_big_cities_come_first_and_the_counties_last(db_session: AsyncSession) -> None:
    await store(
        db_session,
        sold("SKAWINA", "1206", 150),
        sold("ZIELONKI", "1206", 140),
        sold("RZESZÓW", "1863", 200),
        sold("KRAKÓW", "1261", 1),
    )
    assert list(await links(db_session)) == [
        "krakow",
        "rzeszow",
        "skawina",
        "zielonki",
        "powiat-krakowski",
    ]


async def test_the_register_is_not_counted_for_every_page(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await store(db_session, sold("SKAWINA", "1206"))
    before = await links(db_session)
    await store(db_session, sold("ZIELONKI", "1206"))
    assert await links(db_session) == before
    monkeypatch.setattr(register_places, "KEPT_SECONDS", 0)
    assert "zielonki" in await links(db_session)


async def test_the_first_load_shows_at_once(db_session: AsyncSession) -> None:
    assert await links(db_session) == {}
    await store(db_session, sold("KRAKÓW", "1261"))
    assert await links(db_session) == {"krakow": CITY}


def test_the_register_is_read_in_every_loop() -> None:
    """Two readers wait for one another in one loop, and later in another."""

    class Session:
        bind = type("Database", (), {})()

        def get_bind(self) -> Any:
            return self.bind

    async def both() -> Any:
        return await asyncio.gather(places_with_prices(one), places_with_prices(two))

    one: Any = Session()
    two: Any = Session()

    async def slowly(session: Any) -> tuple[()]:
        await asyncio.sleep(0)
        return ()

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(register_places, "read_places", slowly)
        assert asyncio.run(both()) == asyncio.run(both()) == [(), ()]


async def test_the_registered_sales_are_of_the_days_the_page_names(
    db_session: AsyncSession,
) -> None:
    new = "rynekPierwotny"
    await store(
        db_session,
        sold("SKAWINA", "1206", days_ago=30),
        sold("SKAWINA", "1206", days_ago=60),
        sold("SKAWINA", "1206", 7, market=new, days_ago=45),
        sold("SKAWINA", "1206", 9, market=new, days_ago=10),
    )
    place = await place_called(db_session, "skawina")
    assert place is not None
    figures = (await page_of(db_session, place)).figures
    assert (figures.sample_size, figures.registered_count) == (200, 207)


async def test_the_page_says_sizes_and_years(db_session: AsyncSession) -> None:
    await store(
        db_session,
        sold("SKAWINA", "1206", 60, area=35.0, per_sqm=12_000.0),
        sold("SKAWINA", "1206", MIN_GROUP - 1, area=40.0, per_sqm=11_000.0),
        sold("SKAWINA", "1206", 50, area=80.0, per_sqm=9_000.0, days_ago=400),
    )
    place = await place_called(db_session, "skawina")
    assert place is not None
    figures = (await page_of(db_session, place)).figures

    # Nineteen flats of 40 to 60 metres are too few for a price of their own.
    assert [(s.area_from, s.area_to, s.median_price_per_sqm, s.sales) for s in figures.by_size] == [
        (0, 40, 12_000.0, 60),
        (80, None, 9_000.0, 50),
    ]
    assert [(y.last_day, y.sales) for y in figures.by_year] == [
        (TODAY - timedelta(days=30), 60 + MIN_GROUP - 1),
        (TODAY - timedelta(days=400), 50),
    ]


async def test_a_thin_year_is_not_compared(db_session: AsyncSession) -> None:
    await store(
        db_session,
        sold("SKAWINA", "1206"),
        sold("SKAWINA", "1206", MIN_GROUP - 1, days_ago=400),
    )
    place = await place_called(db_session, "skawina")
    assert place is not None
    assert (await page_of(db_session, place)).figures.by_year == []


async def _get(session: AsyncSession, path: str) -> tuple[int, Any]:
    from fastapi import FastAPI

    from api.routers import places
    from db.database import get_db

    app = FastAPI()
    app.include_router(places.router)
    app.dependency_overrides[get_db] = lambda: session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        answer = await client.get(path)
    return answer.status_code, answer.json()


async def test_a_county_says_its_towns_and_a_town_its_county(db_session: AsyncSession) -> None:
    await store(
        db_session,
        sold("SKAWINA", "1206", 120, per_sqm=10_000.0),
        sold("ZIELONKI", "1206", 90, per_sqm=14_000.0),
        sold("MNIKÓW", "1206", 7),
        # The register's other Skawina is no town of this county.
        sold("SKAWINA", "1802", 9, at=(700_000.0, 250_000.0)),
    )
    status, county = await _get(db_session, "/places/powiat-krakowski")
    assert status == 200
    assert (county["kind"], county["place"], county["region"]) == (
        "county",
        "krakowski",
        "małopolskie",
    )
    assert county["sample_size"] == 217
    # Seven sales are no price, and ninety are no page.
    assert county["towns"] == [
        {"name": "Skawina", "slug": "skawina", "median_price_per_sqm": 10_000.0, "sales": 120},
        {"name": "Zielonki", "slug": "", "median_price_per_sqm": 14_000.0, "sales": 90},
    ]

    status, town = await _get(db_session, "/places/skawina")
    assert status == 200
    assert town["county"] == {"name": "krakowski", "slug": "powiat-krakowski"}
    assert town["sample_size"] == 120
    # What was measured in this county, and three figures of it.
    assert set(town["accuracy"]) == {"tested", "answered", "median_error"}

    _, catalogue = await _get(db_session, "/places")
    assert [(p["slug"], p["kind"], p["sales"]) for p in catalogue["places"]] == [
        ("skawina", "city", 120),
        ("powiat-krakowski", "county", 217),
    ]
    assert catalogue["places"][0]["last_sale"] == (TODAY - timedelta(days=30)).isoformat()


@pytest.mark.parametrize("path", ["/places/zielonki", "/places/skawina/centrum", "/places/none"])
async def test_a_place_without_a_page_is_not_found(db_session: AsyncSession, path: str) -> None:
    await store(db_session, sold("SKAWINA", "1206"))
    status, _ = await _get(db_session, path)
    assert status == 404


async def test_a_place_whose_sales_are_gone_is_not_found(db_session: AsyncSession) -> None:
    await store(db_session, sold("SKAWINA", "1206"))
    assert (await _get(db_session, "/places/skawina"))[0] == 200
    await db_session.execute(delete(PropertyTransaction))
    await db_session.commit()
    assert (await _get(db_session, "/places/skawina"))[0] == 404


async def test_the_english_name_of_warsaw_leads_to_it(db_session: AsyncSession) -> None:
    await store(db_session, sold("WARSZAWA", "1465", 3))
    status, city = await _get(db_session, "/places/warsaw")
    assert (status, city["slug"]) == (200, "warszawa")
