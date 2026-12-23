"""An agent brings their listings, picks some for a client, and sees what the client liked."""

import json
import re
from typing import Optional

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from api.deps.auth import get_current_active_user
from api.middleware.rate_limit import reset_route_limits
from api.routers import own_properties, shortlists
from db.database import get_db
from db.models import AgentProperty, ShortlistItem, User

pytestmark = pytest.mark.asyncio

SHEET = (
    "Nr oferty;Tytuł;Miasto;Ulica;Cena;Powierzchnia;Pokoje;Piętro;Balkon;Telefon\n"
    "A-1;Jasne mieszkanie;Kraków;Długa 5;549000;54,5;3;2;tak;600100200\n"
    "A-2;Dom z ogrodem;Kraków;Krótka 1;1250000;140;5;;;\n"
    "A-3;Kawalerka;Łódź;;289000;28;1;;;\n"
    ";;;;1;;;;;\n"
)

# Everything the reader of a link is told, and nothing else.
PUBLIC = {
    "id",
    "liked",
    "title",
    "description",
    "city",
    "district",
    "property_type",
    "listing_type",
    "price",
    "currency",
    "area_sqm",
    "rooms",
    "floor",
    "total_floors",
    "year_built",
    "has_parking",
    "has_garden",
    "has_garage",
    "is_furnished",
    "has_balcony",
    "has_elevator",
    "monthly_costs",
    "energy_rating",
    "confirmed_on",
    "address",
    "photos",
}


class Browser(AsyncClient):
    """Somebody at the site: a signed-in person, or nobody."""

    person: Optional[str] = "anna"


@pytest.fixture
async def client(db_session):
    reset_route_limits()
    people = {
        name: User(id=name, email=f"{name}@example.com", full_name=f"{name} the agent", role=role)
        for name, role in (("anna", "agent"), ("ben", "agent"), ("carl", "user"))
    }
    db_session.add_all(people.values())
    await db_session.flush()
    app = FastAPI()
    app.include_router(own_properties.router)
    app.include_router(shortlists.router)
    browser = Browser(transport=ASGITransport(app=app), base_url="http://test")

    def signed_in():
        if browser.person is None:
            raise HTTPException(status_code=401)
        return people[browser.person]

    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_active_user] = signed_in
    async with browser:
        yield browser
    reset_route_limits()


async def _import(client, sheet: str = SHEET, name: str = "oferty.csv", **form):
    return await client.post(
        "/me/properties/import",
        files={"file": (name, sheet.encode())},
        data={"listing_type": "sale", "currency": "PLN", **form},
    )


@pytest.fixture
async def flats(client) -> dict[str, dict]:
    response = await _import(client)
    assert response.status_code == 200, response.text
    listed = (await client.get("/me/properties")).json()
    return {flat["reference"]: flat for flat in listed["items"]}


async def _shortlist(client, flats, *references: str) -> dict:
    ids = [flats[reference]["id"] for reference in references]
    response = await client.post("/shortlists", json={"name": "Pani Ewa", "property_ids": ids})
    assert response.status_code == 201, response.text
    return dict(response.json())


async def _share(client, shortlist: dict) -> str:
    response = await client.post(f"/shortlists/{shortlist['id']}/share")
    assert response.status_code == 200, response.text
    return str(response.json()["share_token"])


async def _react(client, token: str, item: str, liked: bool = True):
    return await client.put(f"/shortlists/shared/{token}/items/{item}", json={"liked": liked})


# --- The agent's own listings ---------------------------------------------------


async def test_a_sheet_becomes_listings_and_says_what_did_not_come_in(client):
    answer = (await _import(client)).json()

    assert answer["imported"] == 3
    assert answer["errors"] == [{"row": 5, "field": "city", "reason": "missing"}]
    assert answer["ignored_columns"] == ["Telefon"]


async def test_the_listings_stand_in_the_order_of_the_sheet_the_newest_sheet_first(client):
    for sheet in ("AB", "CD"):
        rows = "".join(f"{row};Kraków\n" for row in sheet)
        await _import(client, f"numer;miasto\n{rows}")

    listed = (await client.get("/me/properties")).json()["items"]

    assert [flat["reference"] for flat in listed] == ["C", "D", "A", "B"]


async def test_the_same_sheet_again_adds_nothing_and_undoes_no_correction(client, flats):
    flat = flats["A-1"]
    await client.patch(f"/me/properties/{flat['id']}", json={"price": 530_000})

    answer = (await _import(client)).json()

    assert (answer["imported"], answer["already_there"]) == (0, 3)
    listed = (await client.get("/me/properties", params={"q": "długa"})).json()
    assert [f["price"] for f in listed["items"]] == [530_000]
    assert listed["total"] == 1


async def test_a_sheet_that_is_none_says_why(client):
    response = await _import(client, "a;b\n1;2\n")
    assert (response.status_code, response.json()["detail"]["code"]) == (422, "no_city_column")
    assert (await _import(client, "x", "a.pdf")).json()["detail"]["code"] == "format"


async def test_an_account_has_room_for_so_many_listings(client, monkeypatch):
    monkeypatch.setattr(own_properties, "MAX_PROPERTIES", 2)

    response = await _import(client)

    assert (response.status_code, response.json()["detail"]["code"]) == (422, "account_full")
    assert (await client.get("/me/properties")).json()["total"] == 0


async def test_a_correction_changes_what_it_names(client, flats):
    flat = flats["A-1"]

    response = await client.patch(
        f"/me/properties/{flat['id']}",
        json={"title": "Mieszkanie po remoncie", "floor": 3, "has_balcony": None},
    )

    assert response.status_code == 200, response.text
    changed = response.json()
    assert (changed["title"], changed["floor"]) == ("Mieszkanie po remoncie", 3)
    assert changed["has_balcony"] is None
    assert (changed["price"], changed["address"]) == (549_000, "Długa 5")


@pytest.mark.parametrize(
    "wrong",
    [{"city": None}, {"city": " "}, {"price": -1}, {"area_sqm": 0}, {"listing_type": "gift"}]
    + [{"currency": "złoty"}, {"user_id": "ben"}, {"rooms": 1e9}, {"monthly_costs": -1}]
    + [{"energy_rating": "Z"}, {"location_precision": "somewhere"}]
    + [{"confirmed_on": "2999-01-01"}, {"confirmed_on": "1200-01-01"}],
)
async def test_a_correction_that_makes_no_sense_is_refused(client, flats, wrong):
    response = await client.patch(f"/me/properties/{flats['A-1']['id']}", json=wrong)

    assert response.status_code == 422


async def test_the_facts_a_buyer_asks_about_are_kept(client, flats):
    facts = {
        "monthly_costs": 650.5,
        "energy_rating": "A+",
        "location_precision": "street",
        "confirmed_on": "2026-12-20",
        "total_floors": 4,
        "year_built": 1998,
    }

    changed = await client.patch(f"/me/properties/{flats['A-1']['id']}", json=facts)

    assert changed.status_code == 200, changed.text
    assert {name: changed.json()[name] for name in facts} == facts
    [listed] = (await client.get("/me/properties", params={"q": "A-1"})).json()["items"]
    assert {name: listed[name] for name in facts} == facts


# --- A sheet with columns of its own --------------------------------------------

FOREIGN = "Ort;Kosten;Zimmer\nKraków;500000;3\n;1;1\n"
MAPPING = {"0": "city", "1": "price", "2": "rooms"}


async def _preview(client, sheet: str = SHEET, **form):
    return await client.post(
        "/me/properties/import/preview",
        files={"file": ("oferty.csv", sheet.encode())},
        data={"listing_type": "sale", "currency": "PLN", **form},
    )


async def test_a_sheet_is_looked_at_before_anything_is_written(client):
    asked = (await _preview(client, FOREIGN)).json()
    assert [(c["header"], c["field"], c["samples"]) for c in asked["columns"]] == [
        ("Ort", None, ["Kraków"]),
        ("Kosten", None, ["500000", "1"]),
        ("Zimmer", None, ["3", "1"]),
    ]
    assert (asked["rows"], asked["new"], asked["errors"]) == (0, 0, [])

    told = (await _preview(client, FOREIGN, mapping=json.dumps(MAPPING))).json()
    assert [column["field"] for column in told["columns"]] == ["city", "price", "rooms"]
    assert (told["rows"], told["new"], told["known"], told["changed"]) == (1, 1, 0, 0)
    assert told["errors"] == [{"row": 3, "field": "city", "reason": "missing"}]
    assert (await client.get("/me/properties")).json()["total"] == 0


async def test_a_sheet_with_foreign_names_comes_in_after_the_mapping(client):
    refused = await _import(client, FOREIGN)
    assert refused.json()["detail"]["code"] == "no_city_column"

    answer = await _import(client, FOREIGN, mapping=json.dumps(MAPPING), property_type="house")

    assert answer.json()["imported"] == 1
    [flat] = (await client.get("/me/properties", params={"city": "krakow", "min_rooms": 3})).json()[
        "items"
    ]
    assert (flat["price"], flat["currency"], flat["property_type"]) == (500_000, "PLN", "house")


@pytest.mark.parametrize("mapping", ["{", "[]", '{"x": "city"}', '{"0": "colour"}', '{"0": 5}'])
async def test_a_mapping_that_is_none_is_refused(client, mapping):
    for ask in (_preview, _import):
        response = await ask(client, FOREIGN, mapping=mapping)
        assert (response.status_code, response.json()["detail"]["code"]) == (422, "mapping")


async def test_a_newer_sheet_changes_what_it_says_when_the_agent_wants_it(client, flats):
    """Without the wish a correction made here would be lost to an old sheet."""
    await client.patch(
        f"/me/properties/{flats['A-1']['id']}",
        json={"title": "Po remoncie", "property_type": "loft"},
    )
    newer = "Nr oferty;Tytuł;Miasto;Cena\nA-1;;Kraków;530000\nA-2;Dom z ogrodem;Kraków;1250000\n"

    seen = (await _preview(client, newer)).json()
    assert (seen["new"], seen["known"], seen["changed"]) == (0, 2, 1)
    kept = (await _import(client, newer)).json()
    assert (kept["imported"], kept["updated"], kept["already_there"]) == (0, 0, 2)
    changed = (await _import(client, newer, update="true")).json()
    assert (changed["imported"], changed["updated"], changed["already_there"]) == (0, 1, 1)

    [flat] = (await client.get("/me/properties", params={"q": "A-1"})).json()["items"]
    assert flat["price"] == 530_000
    assert flat["title"] == "Po remoncie", "an empty cell takes nothing back"
    assert flat["property_type"] == "loft", "and neither does an answer of the form"
    again = (await _import(client, newer, update="true")).json()
    assert (again["updated"], again["already_there"]) == (0, 2)


# --- And out again -------------------------------------------------------------


async def _everything(client) -> list[dict]:
    items = (await client.get("/me/properties", params={"limit": 100})).json()["items"]
    own = {"id", "created_at", "updated_at"}
    return [{name: value for name, value in item.items() if name not in own} for item in items]


async def _export(client, form: str) -> bytes:
    response = await client.get("/me/properties/export", params={"format": form})
    assert response.status_code == 200, response.text
    assert f".{form}" in response.headers["content-disposition"]
    return bytes(response.content)


async def _bring_back(client, form: str, file: bytes, **answers) -> dict:
    response = await client.post(
        "/me/properties/import",
        files={"file": (f"a.{form}", file)},
        data={"listing_type": "rent", "currency": "USD", **answers},
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


@pytest.mark.parametrize("form", ["xlsx", "csv"])
async def test_what_went_out_comes_back_the_same(client, flats, form):
    await _create(client, title="=1+1", description='a\n\'=b;"c"', price=1250.125, rooms=2.5)
    await _create(client, title="Twin")
    await _create(client, title="Twin")
    await client.patch(
        f"/me/properties/{flats['A-2']['id']}",
        json={"currency": None, "has_garden": False, "confirmed_on": "2026-12-20"},
    )
    before = await _everything(client)
    assert len(before) == 6
    file = await _export(client, form)

    same = await _bring_back(client, form, file, update="true")
    assert (same["imported"], same["updated"], same["already_there"]) == (0, 0, 6)
    client.person = "ben"
    brought = await _bring_back(client, form, file)

    assert (brought["imported"], brought["errors"], brought["unclear"]) == (6, [], [])
    assert await _everything(client) == before


async def test_a_number_changed_in_the_file_is_changed_here(client, flats):
    """The file knows which listing a row was, whatever its number is now."""
    lines = (await _export(client, "csv")).decode("utf-8-sig").splitlines()
    await client.patch(f"/me/properties/{flats['A-3']['id']}", json={"reference": "Z-9"})
    edited = [re.sub("^A-2;", "z-9;", re.sub("^A-1;", "B-1;", line)) for line in lines]
    assert [line.partition(";")[0] for line in edited] == ["Number", "B-1", "z-9", "A-3"]

    answer = await _bring_back(client, "csv", "\n".join(edited).encode(), update="true")

    assert [(e["field"], e["reason"]) for e in answer["errors"]] == [("reference", "taken")]
    numbers = {flat["reference"] for flat in await _everything(client)}
    assert numbers == {"B-1", "A-2", "A-3"}, "A-3 is what the file still calls Z-9"
    again = (await _import(client, "numer;miasto\nb-1;Kraków\n")).json()
    assert again["already_there"] == 1


async def test_a_row_that_was_copied_in_the_file_is_another_listing(client):
    await _create(client, title="Lokal 1", reference="L-1", price=1)
    head, row = (await _export(client, "csv")).decode("utf-8-sig").splitlines()
    file = "\n".join([head, row, row.replace("L-1", "L-2"), row]).encode()

    answer = await _bring_back(client, "csv", file)

    assert (answer["imported"], answer["already_there"]) == (1, 1)
    assert [(e["row"], e["reason"]) for e in answer["errors"]] == [(4, "repeated")]


async def test_the_file_of_another_account_comes_in_once(client):
    await _create(client, title="Bez numeru")
    file = await _export(client, "xlsx")
    client.person = "ben"

    answers = [await _bring_back(client, "xlsx", file) for _ in range(2)]

    assert [a["imported"] for a in answers] == [1, 0]


async def test_the_answer_says_which_listing_each_row_became(client, flats):
    """The photos of an archive go to the new listings, and only to those."""
    file = await _export(client, "xlsx")
    await client.delete(f"/me/properties/{flats['A-1']['id']}")

    answer = await _bring_back(client, "xlsx", file)

    [back] = (await client.get("/me/properties", params={"q": "A-1"})).json()["items"]
    assert answer["records"] == {flats["A-1"]["id"]: back["id"]}
    plain = await _import(client, "numer;miasto\nX-1;Kraków\n")
    assert plain.json()["records"] == {}, "a sheet of somebody else names no listing of ours"


async def test_an_account_without_listings_gives_a_file_with_the_columns(client):
    text = (await _export(client, "csv")).decode("utf-8-sig")

    assert "city" in text.lower() and len(text.splitlines()) == 1


# --- Written by hand ------------------------------------------------------------

BY_HAND = {"city": "Łódź", "property_type": "house", "listing_type": "sale"}


async def _create(client, **facts):
    return await client.post("/me/properties", json={**BY_HAND, **facts})


async def test_a_listing_is_written_by_hand_and_says_only_what_was_said(client):
    created = await _create(client, title="Dom", reference=" D-7 ", price=1, has_garden=False)

    assert created.status_code == 201, created.text
    listing = created.json()
    assert (listing["title"], listing["reference"], listing["price"]) == ("Dom", "D-7", 1)
    assert listing["has_garden"] is False
    assert [listing[name] for name in ("rooms", "currency", "has_garage", "address")] == [None] * 4
    [listed] = (await client.get("/me/properties")).json()["items"]
    times = {"created_at", "updated_at"}
    assert {k: v for k, v in listed.items() if k not in times} == {
        k: v for k, v in listing.items() if k not in times
    }


@pytest.mark.parametrize("missing", ["city", "property_type", "listing_type"])
async def test_a_listing_is_somewhere_is_something_and_is_for_sale_or_rent(client, missing):
    facts = {name: value for name, value in BY_HAND.items() if name != missing}

    assert (await client.post("/me/properties", json=facts)).status_code == 422
    assert (await client.post("/me/properties", json={**facts, missing: None})).status_code == 422


async def test_a_number_is_one_listing_wherever_it_came_from(client, flats):
    """By hand, from a sheet, or by a change of the number: the same number is taken."""
    taken = await _create(client, reference="a-1")
    assert (taken.status_code, taken.json()["detail"]["code"]) == (409, "reference_taken")
    moved = await client.patch(
        f"/me/properties/{flats['A-2']['id']}", json={"reference": "A-1", "price": 5}
    )
    assert (moved.status_code, moved.json()["detail"]["code"]) == (409, "reference_taken")
    [kept] = (await client.get("/me/properties", params={"q": "A-2"})).json()["items"]
    assert kept["price"] == 1_250_000

    assert (await _create(client, reference="H-1")).status_code == 201
    sheet = await _import(client, "numer;miasto\nh-1;Lublin\n")
    assert (sheet.json()["imported"], sheet.json()["already_there"]) == (0, 1)
    assert (await _create(client)).status_code == 201
    assert (await _create(client)).status_code == 201, "two without a number are two"


async def test_a_new_number_replaces_the_old_one(client, flats):
    flat = flats["A-1"]["id"]
    same = await client.patch(f"/me/properties/{flat}", json={"reference": "A-1"})
    assert same.status_code == 200, "its own number is not taken by somebody else"
    assert (
        await client.patch(f"/me/properties/{flat}", json={"reference": "B-1"})
    ).status_code == 200

    again = (await _import(client)).json()

    assert (again["imported"], again["already_there"]) == (1, 2), "A-1 is free again"
    without = await client.patch(f"/me/properties/{flat}", json={"reference": None})
    assert (without.status_code, without.json()["reference"]) == (200, None)
    assert (await _create(client, reference="B-1")).status_code == 201


async def test_there_is_no_room_for_one_more(client, flats, monkeypatch):
    monkeypatch.setattr(own_properties, "MAX_PROPERTIES", 3)

    refused = await _create(client)

    assert (refused.status_code, refused.json()["detail"]["code"]) == (422, "account_full")


async def test_a_deleted_listing_is_nowhere_any_more(client, flats):
    shortlist = await _shortlist(client, flats, "A-1", "A-2")
    token = await _share(client, shortlist)
    path = f"/me/properties/{flats['A-1']['id']}"

    assert (await client.delete(path)).status_code == 204

    assert (await client.get("/me/properties", params={"q": "jasne"})).json()["total"] == 0
    assert (await client.patch(path, json={"price": 1})).status_code == 404
    assert (await client.delete(path)).status_code == 404
    own = (await client.get(f"/shortlists/{shortlist['id']}")).json()["items"]
    assert [item["property"]["reference"] for item in own] == ["A-2"]
    client.person = None
    seen = (await client.get(f"/shortlists/shared/{token}")).json()["items"]
    assert [item["title"] for item in seen] == ["Dom z ogrodem"]
    gone = shortlist["items"][0]["id"]
    assert (await _react(client, token, gone)).status_code == 404


async def test_a_deleted_listing_can_be_brought_again(client, flats):
    await client.delete(f"/me/properties/{flats['A-1']['id']}")

    assert (await _import(client)).json()["imported"] == 1


async def test_nobody_deletes_somebody_elses_listing(client, flats):
    client.person = "ben"

    assert (await client.delete(f"/me/properties/{flats['A-1']['id']}")).status_code == 404
    client.person = "anna"
    assert (await client.get("/me/properties")).json()["total"] == 3


async def test_listings_belong_to_the_agent_who_brought_them(client, flats):
    flat = flats["A-1"]["id"]
    client.person = "ben"
    assert (await client.get("/me/properties")).json()["items"] == []
    assert (await client.patch(f"/me/properties/{flat}", json={"price": 1})).status_code == 404
    response = await client.post("/shortlists", json={"name": "x", "property_ids": [flat]})
    assert response.status_code == 404
    assert (await _import(client)).json()["imported"] == 3, "the same number of another agent"


@pytest.mark.parametrize("person, status", [("carl", 403), (None, 401)])
async def test_the_desk_is_an_agents(client, person, status):
    client.person = person
    for path in ("/me/properties", "/shortlists"):
        assert (await client.get(path)).status_code == status
    assert (await _import(client)).status_code == status


# --- A search of them -----------------------------------------------------------

SEARCHED = (
    "numer;miasto;rodzaj;typ oferty;cena;waluta;powierzchnia;pokoje;klasa energetyczna\n"
    "A;Kraków;mieszkanie;sprzedaż;500000;PLN;50;2;B\n"
    "B;Kraków;mieszkanie;sprzedaż;200000;EUR;70;3;C\n"
    "C;krakow;dom;sprzedaż;900000;PLN;150;5;\n"
    "D;Łódź;mieszkanie;wynajem;2500;PLN;35;1;\n"
    "E;Łódź;mieszkanie;sprzedaż;;;;;\n"
)


@pytest.mark.parametrize(
    "filters, found",
    [
        ({}, "ABCDE"),
        ({"listing_type": "rent"}, "D"),
        ({"property_type": "house"}, "C"),
        ({"city": "Kraków"}, "ABC"),
        ({"city": "lodz"}, "DE"),
        ({"city": "Warszawa"}, ""),
        ({"max_price": 600_000}, "AD"),
        ({"max_price": 600_000, "listing_type": "sale"}, "A"),
        ({"max_price": 200_000, "currency": "EUR"}, "B"),
        ({"min_price": 500_000}, "AC"),
        ({"min_area": 50, "max_area": 70}, "AB"),
        ({"min_rooms": 3}, "BC"),
        ({"min_rooms": 1, "max_rooms": 2}, "AD"),
        ({"energy_rating": "B"}, "A"),
        ({"q": "krakow", "min_area": 100}, "C"),
    ],
)
async def test_every_filter_means_what_it_says(client, filters, found):
    """A listing that does not say its price is under no price, and 200 000 EUR is not
    under 600 000 PLN."""
    await _import(client, SEARCHED)

    answer = (await client.get("/me/properties", params=filters)).json()

    assert "".join(flat["reference"] for flat in answer["items"]) == found
    assert answer["total"] == len(found)
    assert answer["cities"] == ["Kraków", "Łódź"], "every city there is, once, to choose from"


@pytest.mark.parametrize(
    "wrong", [{"min_price": -1}, {"property_type": "castle"}, {"pokoje": 3}, {"max_rooms": "x"}]
)
async def test_a_filter_nobody_knows_is_refused_and_not_ignored(client, wrong):
    assert (await client.get("/me/properties", params=wrong)).status_code == 422


# --- The shortlist and its link -------------------------------------------------


async def test_the_client_answers_without_an_account_and_the_agent_sees_it(client, flats):
    shortlist = await _shortlist(client, flats, "A-2", "A-1")
    token = await _share(client, shortlist)

    client.person = None
    response = await client.get(f"/shortlists/shared/{token}")
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    items = response.json()["items"]
    assert [item["title"] for item in items] == ["Dom z ogrodem", "Jasne mieszkanie"]
    assert [item["liked"] for item in items] == [False, False]
    liked = await _react(client, token, items[1]["id"])
    assert (liked.status_code, liked.json()["liked"]) == (200, True)

    client.person = "anna"
    seen = (await client.get(f"/shortlists/{shortlist['id']}")).json()
    assert [(i["property"]["reference"], i["liked"]) for i in seen["items"]] == [
        ("A-2", False),
        ("A-1", True),
    ]
    assert seen["items"][1]["reacted_at"]
    [line] = (await client.get("/shortlists")).json()["items"]
    assert (line["name"], line["property_count"], line["liked_count"]) == ("Pani Ewa", 2, 1)


async def test_the_link_tells_the_client_about_the_flats_and_nothing_else(client, flats):
    token = await _share(client, await _shortlist(client, flats, "A-1"))
    client.person = None

    response = await client.get(f"/shortlists/shared/{token}")

    assert response.json().keys() == {"items"}
    assert response.json()["items"][0].keys() == PUBLIC
    for private in ("Ewa", "anna", "A-1", "Długa", token, flats["A-1"]["id"], "oferty.csv"):
        assert private not in response.text, private


@pytest.mark.parametrize(
    "precision, address, district",
    [
        ("exact", "Długa 5", "Podgórze"),
        ("street", "Długa", "Podgórze"),
        ("district", None, "Podgórze"),
        ("city", None, None),
        (None, None, "Podgórze"),
    ],
)
async def test_the_client_is_told_as_much_of_the_address_as_the_agent_says(
    client, flats, precision, address, district
):
    flat = flats["A-1"]["id"]
    change = {"location_precision": precision, "district": "Podgórze"}
    assert (await client.patch(f"/me/properties/{flat}", json=change)).status_code == 200
    token = await _share(client, await _shortlist(client, flats, "A-1"))
    client.person = None

    answer = await client.get(f"/shortlists/shared/{token}")

    [item] = answer.json()["items"]
    assert (item["address"], item["district"]) == (address, district)
    assert "location_precision" not in item
    assert "Długa 5" not in answer.text or precision == "exact"


async def test_an_answer_can_be_repeated_and_taken_back(client, flats, db_session):
    shortlist = await _shortlist(client, flats, "A-1")
    token = await _share(client, shortlist)
    item = shortlist["items"][0]["id"]
    client.person = None

    for liked in (True, True, False):
        assert (await _react(client, token, item, liked)).json()["liked"] is liked

    assert await db_session.scalar(select(func.count()).select_from(ShortlistItem)) == 1
    left = await db_session.scalar(select(ShortlistItem.reacted_at))
    assert left is None


async def test_a_link_answers_for_its_own_list_only(client, flats):
    token = await _share(client, await _shortlist(client, flats, "A-1"))
    other = await _shortlist(client, flats, "A-2")
    client.person = None

    assert (await _react(client, token, other["items"][0]["id"])).status_code == 404
    assert (await client.get(f"/shortlists/shared/{other['id']}")).status_code == 404


async def test_a_link_that_was_taken_back_opens_nothing_and_never_returns(client, flats):
    shortlist = await _shortlist(client, flats, "A-1")
    old = await _share(client, shortlist)
    assert await _share(client, shortlist) == old, "a list has one link"
    item = shortlist["items"][0]["id"]
    await _react(client, old, item)

    assert (await client.delete(f"/shortlists/{shortlist['id']}/share")).status_code == 204

    assert (await client.get(f"/shortlists/shared/{old}")).status_code == 404
    assert (await _react(client, old, item, False)).status_code == 404
    new = await _share(client, shortlist)
    assert new != old
    [kept] = (await client.get(f"/shortlists/shared/{new}")).json()["items"]
    assert kept["liked"] is True, "what the client said is still known"


async def test_a_shortlist_is_nobody_elses(client, flats):
    shortlist = await _shortlist(client, flats, "A-1")
    client.person = "ben"

    path = f"/shortlists/{shortlist['id']}"
    assert (await client.get(path)).status_code == 404
    assert (await client.post(f"{path}/share")).status_code == 404
    assert (await client.delete(f"{path}/share")).status_code == 404
    assert (await client.get("/shortlists")).json()["items"] == []


@pytest.mark.parametrize("wrong", [{"name": " "}, {"property_ids": []}, {"property_ids": None}])
async def test_a_shortlist_has_a_name_and_something_in_it(client, flats, wrong):
    whole = {"name": "Ewa", "property_ids": [flats["A-1"]["id"]]}

    assert (await client.post("/shortlists", json={**whole, **wrong})).status_code == 422


async def test_the_same_flat_twice_is_one_flat(client, flats):
    assert len((await _shortlist(client, flats, "A-1", "A-1"))["items"]) == 1


async def test_one_address_does_not_answer_a_hundred_times_a_minute(client, flats, monkeypatch):
    from config.settings import get_settings

    monkeypatch.setattr(get_settings(), "api_rate_limit_enabled", True)
    shortlist = await _shortlist(client, flats, "A-1")
    token = await _share(client, shortlist)

    answers = [await _react(client, token, shortlist["items"][0]["id"]) for _ in range(31)]

    assert {a.status_code for a in answers[:30]} == {200}
    assert answers[30].status_code == 429


async def test_own_listings_are_not_in_the_catalogue(client, flats, db_session):
    """They are rows of an agent. Nothing writes them where the search reads."""
    assert await db_session.scalar(select(func.count()).select_from(AgentProperty)) == 3
    assert not hasattr(own_properties, "get_vector_store")
