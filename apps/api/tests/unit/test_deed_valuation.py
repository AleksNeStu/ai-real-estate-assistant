"""A valuation from registered sales: what it stands on, and what it says on paper."""

import io
import json
import statistics
from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi import HTTPException, Response, UploadFile
from PIL import Image
from pydantic import ValidationError

from api.routers import deed_valuations as routes
from data.rcn.rcn_ingest import to_row
from data.rcn.rcn_models import RCNAddress, RCNTransaction
from db.agency_repos import AgencyRepository
from db.models import PropertyTransaction
from db.repositories import UserRepository
from db.schemas.deed_valuations import BrandUpdate, DeedValuationCreate, LeftOut
from services import deed_backtest
from services.account_data import export_account
from services.deed_valuation import (
    ENOUGH,
    KEPT,
    USED,
    Flat,
    from_store,
    most_alike,
    street_in_register,
    to_store,
    whereabouts,
    worth,
)

TODAY = date.today()
AT = (500_000.0, 200_000.0)
FLAT = Flat(city="Kraków", street="Długa", number="5", area_sqm=50)


def _sale(key: str, per_sqm: float = 10_000, **more: Any) -> RCNTransaction:
    days, metres = more.pop("days", 30), more.pop("metres", 0)
    area = more.pop("area", 50.0)
    facts: dict[str, Any] = {
        "teryt": "126101_1",
        "address": RCNAddress("KRAKÓW", "DŁUGA", "5"),
        "transaction_date": TODAY - timedelta(days=days),
        "market": "rynekWtorny",
        "x": AT[0] + metres,
        "y": AT[1],
        **more,
    }
    return RCNTransaction(external_id=key, area_sqm=area, price=per_sqm * area, **facts)


def _ids(sales: list[RCNTransaction], flat: Flat = FLAT, at: Any = AT) -> list[str]:
    return [deed.id for deed in most_alike(flat, sales, TODAY, at)]


# Which sales are like the flat


def test_the_nearest_most_similar_and_newest_come_first():
    sales = [
        _sale("far", metres=2_000),
        _sale("old", days=600),
        _sale("bigger", area=60.0),
        _sale("same"),
    ]

    assert _ids(sales) == ["same", "bigger", "old", "far"]


@pytest.mark.parametrize(
    "other",
    [
        {"metres": 5_001},
        {"area": 66.0},
        {"days": 731},
        {"days": 0},
        {"days": -400},
        {"market": "rynekPierwotny"},
        {"market": "nan"},
        {"x": None, "y": None, "address": RCNAddress("KRAKÓW", "KRÓTKA", "1")},
    ],
)
def test_a_sale_that_says_nothing_about_the_flat_is_not_compared(other):
    assert _ids([_sale("same"), _sale("other", **other)]) == ["same"]


def test_a_sale_the_register_puts_nowhere_counts_on_the_same_street():
    [deed] = most_alike(FLAT, [_sale("here", x=None, y=None)], TODAY, AT)

    assert (deed.id, deed.distance) == ("here", None)


def test_what_developers_sold_is_a_market_of_its_own():
    sales = [_sale("old"), _sale("new", market="rynekPierwotny")]
    by = {m: Flat(city="Kraków", area_sqm=50, market=m) for m in ("secondary", "primary", "any")}

    assert _ids(sales, by["secondary"]) == ["old"]
    assert _ids(sales, by["primary"]) == ["new"]
    assert set(_ids(sales, by["any"])) == {"old", "new"}


def test_a_share_of_a_flat_and_a_slip_of_the_pen_are_no_prices():
    sales = [_sale(f"s{i}") for i in range(9)]

    assert len(_ids([*sales, _sale("gift", 1_000), _sale("typo", 100_000)])) == 9


def test_the_flat_is_found_by_its_house_and_then_by_its_street():
    sales = [
        _sale("house", metres=100),
        _sale("street", metres=900, address=RCNAddress("KRAKÓW", "DŁUGA", "90")),
        _sale("nowhere", x=None, y=None),
    ]

    assert whereabouts(FLAT, sales) == (AT[0] + 100, AT[1])
    assert whereabouts(Flat("Kraków", 50, "długa"), sales) == (AT[0] + 500, AT[1])
    assert whereabouts(Flat("Kraków", 50, "Krótka"), sales) is None
    assert whereabouts(Flat("Kraków", 50), sales) is None


@pytest.mark.parametrize(
    "typed, name",
    [
        ("Długa", "DŁUGA"),
        ("ul. długa", "DŁUGA"),
        ("Zamoyskiego", "JANA ZAMOYSKIEGO"),
        ("os. Złotego Wieku", "OSIEDLE ZŁOTEGO WIEKU"),
        ("św. Teresy", "SW. TERESY"),
        ("Plac Nowy", "NOWY"),
        ("Kowalskiego", None),
        ("Nieznana", None),
        ("os.", None),
        ("", None),
    ],
)
def test_a_street_is_known_the_way_a_person_writes_it(typed, name):
    register = [
        "DŁUGA",
        "DŁUGA BOCZNA",
        "JANA ZAMOYSKIEGO",
        "OSIEDLE ZŁOTEGO WIEKU",
        "SW. TERESY",
        "NOWY",
        "JANA KOWALSKIEGO",
        "ADAMA KOWALSKIEGO",
    ]

    assert street_in_register(typed, register) == name


# The number


def test_whoever_has_the_deeds_gets_the_same_number():
    sales = [_sale(f"s{i:02}", 9_000 + 137 * i, metres=10 * i) for i in range(35)]
    deeds = most_alike(FLAT, sales, TODAY, AT)

    answer = worth(50, deeds)
    again = worth(50, from_store(json.loads(json.dumps(to_store(deeds)))))

    by_hand = statistics.median([deed.price_per_sqm for deed in deeds[:USED]])
    assert answer == again
    assert answer.estimate == round(by_hand * 50)
    assert answer.used == [deed.id for deed in deeds[:USED]]
    assert answer.low is not None and answer.high is not None
    assert answer.low < answer.estimate < answer.high
    assert (answer.farthest, len(deeds)) == (190, 35)


def test_no_more_deeds_are_kept_than_a_person_can_read():
    assert len(_ids([_sale(f"s{i}") for i in range(90)])) == KEPT


def test_the_next_one_takes_the_place_of_one_that_is_left_out():
    deeds = most_alike(FLAT, [_sale(f"s{i:02}", metres=i) for i in range(25)], TODAY, AT)

    used = worth(50, deeds, ["s03"]).used

    assert len(used) == USED and "s03" not in used and "s20" in used


def test_too_few_deeds_give_no_number():
    deeds = most_alike(FLAT, [_sale(f"s{i}") for i in range(ENOUGH)], TODAY, AT)

    assert worth(50, deeds).estimate == 500_000
    fewer = worth(50, deeds, ["s1"])
    assert (fewer.estimate, fewer.low, fewer.high, len(fewer.used)) == (None, None, None, 7)


def test_what_cannot_be_a_flat_is_refused():
    for facts in ({"city": " "}, {"city": "Kraków"}, {"city": "Kraków", "area_sqm": 5}, {"x": 1}):
        with pytest.raises(ValidationError):
            DeedValuationCreate(**facts)
    with pytest.raises(ValidationError):
        LeftOut(reason=" x ")


# An agent's report


@pytest.fixture
async def desk(db_session) -> dict[str, Any]:
    agent = await UserRepository(db_session).create("anna@example.com", role="agent")
    agent.full_name = "Żaneta Łoś"
    for i in range(30):
        db_session.add(
            PropertyTransaction(
                external_id=f"s{i:02}",
                teryt="1261",
                city="KRAKÓW",
                city_norm="KRAKOW",
                street="DŁUGA" if i % 2 else "KRÓTKA",
                street_norm="DŁUGA" if i % 2 else "KROTKA",
                number=str(i),
                area_sqm=48 + i % 5,
                price_brutto=(48 + i % 5) * (10_000 + 100 * i),
                transaction_date=TODAY - timedelta(days=20 + i),
                market_type="rynekWtorny",
                deed_reference=f"Rep. A {i}/2026",
                x_2180=AT[0] + 10 * i,
                y_2180=AT[1],
            )
        )
    await db_session.flush()
    return {"agent": agent, "session": db_session}


async def _made(desk: dict[str, Any], **facts: Any) -> Any:
    body = {"city": "kraków", "street": "Długa", "number": "5", "area_sqm": 50, **facts}
    return await routes.create_valuation(DeedValuationCreate(**body), **desk)


async def test_a_report_lists_every_deed_and_its_numbers_follow_from_them(desk):
    made = await _made(desk)

    used = [deed for deed in made.deeds if deed.used]
    assert made.located and made.used_count == len(used) == USED
    assert made.estimate == round(statistics.median([d.price_per_sqm for d in used]) * 50)
    assert all(deed.reference and deed.distance is not None for deed in used)
    assert made.accuracy is not None and made.accuracy.tested > 100


async def test_a_deed_is_left_out_with_a_reason_and_taken_back_in(desk):
    made = await _made(desk)
    first = made.deeds[0].id

    after = await routes.leave_out(made.id, first, LeftOut(reason="Sold to family"), **desk)
    assert after.deeds[0].left_out == "Sold to family" and not after.deeds[0].used
    assert after.used_count == USED

    back = await routes.take_back_in(made.id, first, **desk)
    assert back.model_dump() == made.model_dump()
    with pytest.raises(HTTPException):
        await routes.leave_out(made.id, "nobody", LeftOut(reason="Because"), **desk)


async def test_a_street_the_register_does_not_know_is_said(desk):
    assert (await _made(desk, street="ul. Długa")).located
    made = await _made(desk, street="Nieznana")

    assert not made.located and made.estimate
    assert {deed.distance for deed in made.deeds} == {None}
    assert made.accuracy is None, "it was measured for flats that were found"


async def test_the_accuracy_of_resales_is_not_told_of_other_markets(desk):
    assert (await _made(desk, market="any")).accuracy is None


async def test_a_place_without_sales_gets_no_number(desk):
    made = await _made(desk, city="Sopot")

    assert (made.estimate, made.used_count, made.deeds, made.accuracy) == (None, 0, [], None)
    assert (await routes.list_valuations(limit=20, offset=0, **desk)).items[0].estimate is None


async def test_the_link_shows_the_same_as_the_agent_sees_until_it_is_taken_back(desk):
    made = await _made(desk)
    await routes.leave_out(made.id, made.deeds[0].id, LeftOut(reason="Sold to family"), **desk)
    shared = await routes.share_valuation(made.id, **desk)
    assert (await routes.share_valuation(made.id, **desk)).share_token == shared.share_token

    seen = await routes.get_shared_valuation(shared.share_token, Response(), desk["session"])

    mine = shared.model_dump(exclude={"id", "share_token", "created_at"})
    assert seen.model_dump(exclude={"brand"}) == mine
    assert seen.brand.person == "Żaneta Łoś"
    assert (await routes.list_valuations(limit=20, offset=0, **desk)).items[0].shared
    await routes.stop_sharing_valuation(made.id, **desk)
    with pytest.raises(HTTPException) as refused:
        await routes.get_shared_valuation(shared.share_token, Response(), desk["session"])
    assert refused.value.status_code == 404


async def test_the_account_has_a_limit_and_a_valuation_can_be_deleted(desk, monkeypatch):
    monkeypatch.setattr(routes, "MAX_VALUATIONS", 1)
    made = await _made(desk)
    with pytest.raises(HTTPException) as refused:
        await _made(desk)
    assert refused.value.detail["code"] == "account_full"

    await routes.delete_valuation(made.id, **desk)

    assert (await routes.list_valuations(limit=20, offset=0, **desk)).total == 0


# The letterhead


def _picture(name: str = "logo.png") -> UploadFile:
    file = io.BytesIO()
    Image.new("RGBA", (300, 120), (0, 90, 80, 255)).save(file, "PNG")
    return UploadFile(io.BytesIO(file.getvalue()), filename=name)


async def test_the_letterhead_starts_with_the_name_and_the_agency(desk):
    agency = AgencyRepository(desk["session"])
    await agency.open("Dom i Klucz", desk["agent"].id)

    first = await routes.get_brand(**desk)
    assert (first.company, first.person, first.has_logo) == ("Dom i Klucz", "Żaneta Łoś", False)

    assert (await routes.set_logo(_picture(), **desk)).company == "Dom i Klucz"
    changed = await routes.update_brand(BrandUpdate(company=" ", phone="600 100 200"), **desk)
    assert (changed.company, changed.phone, changed.has_logo) == (None, "600 100 200", True)
    assert not (await routes.remove_logo(**desk)).has_logo


async def test_a_logo_that_is_no_picture_is_refused(desk):
    with pytest.raises(HTTPException) as refused:
        await routes.set_logo(UploadFile(io.BytesIO(b"<svg/>"), filename="a.svg"), **desk)
    assert refused.value.detail["code"] == "not_a_photo"
    big = UploadFile(io.BytesIO(b"x" * (routes.LOGO_BYTES + 1)), filename="a.png")
    with pytest.raises(HTTPException) as refused:
        await routes.set_logo(big, **desk)
    assert refused.value.status_code == 413


async def test_the_copy_of_an_account_has_the_letterhead_without_the_picture(desk):
    await routes.set_logo(_picture(), **desk)
    await _made(desk)

    data = await export_account(desk["session"], desk["agent"])

    assert "logo" not in data["agent_brands"][0]
    assert data["deed_valuations"][0]["city"] == "kraków"
    json.dumps(data, default=str)


# On paper


def _words(file: bytes) -> str:
    from pypdf import PdfReader

    pages = PdfReader(io.BytesIO(file)).pages
    return " ".join(" ".join(page.extract_text().split()) for page in pages)


async def _paper(desk: dict[str, Any], valuation: str, language: Any = "pl") -> tuple[str, bytes]:
    answer = await routes.download_valuation(valuation, language=language, **desk)
    assert answer.media_type == "application/pdf"
    return answer.headers["content-disposition"], bytes(answer.body)


async def test_the_paper_has_polish_letters_every_deed_and_the_reasons(desk):
    await routes.update_brand(BrandUpdate(company="Dom & Klucz", person="Żaneta Łoś"), **desk)
    await routes.set_logo(_picture(), **desk)
    made = await _made(desk, street="Długa")
    reason = "Sprzedaż w rodzinie <źródło: ąćęłńóśźż>"
    made = await routes.leave_out(made.id, made.deeds[0].id, LeftOut(reason=reason), **desk)

    name, file = await _paper(desk, made.id)
    words = _words(file)

    assert f"analiza-cen-krakow-dluga-{TODAY}.pdf" in name
    for said in (
        "Żaneta Łoś",
        "Dom & Klucz",
        "Orientacyjna cena",
        "Długa 5, kraków",
        "małopolskie",
    ):
        assert said in words, said
    for part in ("Sprzedaż w", "rodzinie", "<źródło:", "ąćęłńóśźż>"):
        assert part in words, part
    for deed in made.deeds:
        assert (deed.reference in words) == deed.used
    assert "Nie jest operatem szacunkowym" in words
    assert b"NotoSans" in file


async def test_the_paper_in_english(desk):
    made = await _made(desk)

    name, file = await _paper(desk, made.id, "en")
    words = _words(file)

    assert "price-analysis-krakow" in name
    assert f"PLN {made.estimate:,.0f}" in words.replace("\u00a0", " ")
    assert "not an appraisal" in words


async def test_the_paper_says_when_there_is_no_number(desk):
    words = _words((await _paper(desk, (await _made(desk, city="Sopot")).id))[1])

    assert "Za mało danych" in words and "Orientacyjna cena" not in words


# How good it is


def _county(noise: float, count: int = 120) -> list[RCNTransaction]:
    return [
        _sale(
            f"n{i:03}",
            10_000 * (1 + noise * (1 if i % 2 else -1)),
            days=1 + 4 * i,
            metres=i,
            transaction_id=f"t{i // 2}",
        )
        for i in range(count)
    ]


def test_the_backtest_finds_the_error_that_is_there():
    exact = deed_backtest.backtest(_county(0), TODAY)
    noisy = deed_backtest.backtest(_county(0.2), TODAY)

    assert exact["median_error"] == 0 and exact["in_range"] == 1
    assert 0.1 < noisy["median_error"] < 0.4
    assert set(exact["counties"]) == {"1261"}


def test_a_sale_is_not_valued_with_the_other_flat_of_its_deed(monkeypatch):
    asked: list[Any] = []
    real = deed_backtest.most_alike

    def seen(flat: Any, others: Any, on: Any, at: Any) -> Any:
        asked.append((on, others))
        return real(flat, others, on, at)

    monkeypatch.setattr(deed_backtest, "most_alike", seen)
    sales = _county(0.1)
    deed_backtest.judge_county(sales, TODAY)

    by_day = {sale.transaction_date: sale.transaction_id for sale in sales}
    assert asked
    for on, others in asked:
        assert all(other.transaction_date < on for other in others)
        assert by_day[on] not in {other.transaction_id for other in others}


def test_a_county_with_few_sales_is_not_judged():
    assert deed_backtest.backtest(_county(0, 20), TODAY)["counties"] == {}


async def test_the_measurement_runs_from_one_command(tmp_path, monkeypatch, capsys):
    file = tmp_path / "deeds.csv"
    columns = deed_backtest.COLUMNS
    lines = [",".join(columns)]
    for sale in _county(0.1):
        row = {
            "external_id": sale.external_id,
            "transaction_id": sale.transaction_id,
            "teryt": sale.teryt,
            "city": "Kraków",
            "area_sqm": sale.area_sqm,
            "price_brutto": sale.price,
            "transaction_date": sale.transaction_date,
            "market_type": sale.market,
            "x_2180": sale.x,
            "y_2180": sale.y,
        }
        lines.append(",".join(str(row.get(name, "")) for name in columns))
    file.write_text("\n".join([*lines, "broken" + "," * (len(columns) - 1)]), encoding="utf-8")
    monkeypatch.setattr(deed_backtest, "RESULT", tmp_path / "accuracy.json")

    await deed_backtest._main(str(file))

    assert json.loads((tmp_path / "accuracy.json").read_text())["tested"] > 0
    assert "1 counties" in capsys.readouterr().out


async def test_the_register_of_an_installation_is_measured(
    db_session, tmp_path, monkeypatch, capsys
):
    for sale in _county(0.1):
        db_session.add(to_row(sale, "https://example.invalid"))
    await db_session.flush()

    @asynccontextmanager
    async def _session():
        yield db_session

    monkeypatch.setattr("db.database.get_session_factory", lambda: _session)
    monkeypatch.setattr(deed_backtest, "RESULT", tmp_path / "accuracy.json")

    await deed_backtest._main(None)

    found = json.loads((tmp_path / "accuracy.json").read_text())
    assert found == deed_backtest.backtest(_county(0.1), TODAY) and found["tested"] > 0
    assert "1 counties" in capsys.readouterr().out


async def test_the_accuracy_is_told_and_its_absence_as_well(monkeypatch):
    routes.measured.cache_clear()
    told = await routes.valuation_accuracy()
    assert told.everywhere.tested == sum(county.tested for county in told.counties)

    monkeypatch.setattr(routes, "measured", lambda: None)
    with pytest.raises(HTTPException):
        await routes.valuation_accuracy()
