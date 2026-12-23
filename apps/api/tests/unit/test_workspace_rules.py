"""The rules of an agent's workspace, one at a time and without the web around them."""

import io
from typing import Any

import pytest
from fastapi import HTTPException, Response, UploadFile

from api.deps.auth import _get_demo_user, get_current_agent
from api.routers import own_properties, shortlists
from api.routers.profile import become_agent
from db.models import AgentProperty, User
from db.repositories import UserRepository
from db.schemas.workspace import (
    AgentPropertyCreate,
    AgentPropertyUpdate,
    ListingQuery,
    Reaction,
    ShortlistCreate,
)
from db.workspace_repos import AgentPropertyRepository, read_facts, write_facts


@pytest.fixture
async def anna(db_session) -> User:
    return await UserRepository(db_session).create("anna@example.com", role="agent")


@pytest.fixture
async def ben(db_session) -> User:
    return await UserRepository(db_session).create("ben@example.com", role="agent")


def _sheet(*rows: str) -> UploadFile:
    text = "\n".join(["numer;miasto;tytuł;cena", *rows])
    return UploadFile(io.BytesIO(text.encode()), filename="oferty.csv")


async def _bring(session, agent: User, *rows: str) -> Any:
    sent = await own_properties.sent_sheet(
        file=_sheet(*rows),
        listing_type="sale",
        property_type=None,
        currency="PLN",
        mapping=None,
    )
    return await own_properties.import_own_properties(
        sent, update=False, agent=agent, session=session
    )


async def _listed(session, agent: User, q: str | None = None) -> list[Any]:
    page = await own_properties.list_own_properties(ListingQuery(q=q), agent=agent, session=session)
    return page.items


def test_a_fact_is_kept_where_it_belongs_and_a_forgotten_one_leaves_nothing():
    row = AgentProperty(id="p1", city="Kraków", details={"floor": 2, "has_balcony": True})
    before = row.details

    write_facts(row, {"price": 5.0, "floor": 3, "has_balcony": None, "year_built": 1990})

    assert row.price == 5.0
    assert row.details == {"floor": 3, "year_built": 1990}
    assert row.details is not before, "a change inside the same object would not be saved"
    facts = read_facts(row)
    assert (facts["id"], facts["city"], facts["floor"]) == ("p1", "Kraków", 3)
    assert "has_balcony" not in facts and "user_id" not in facts


async def test_the_words_of_a_search_are_words_and_not_a_pattern(db_session, anna, ben):
    await _bring(db_session, anna, "A;Kraków;100% nowe;1", "B;Łódź;Zwykłe;2")
    await _bring(db_session, ben, "A;Kraków;100% nowe;1")

    assert [flat.reference for flat in await _listed(db_session, anna, "100%")] == ["A"]
    assert [flat.reference for flat in await _listed(db_session, anna, "%")] == ["A"]
    assert [flat.reference for flat in await _listed(db_session, anna, "  ")] == ["A", "B"]


@pytest.mark.parametrize("typed", ["Łódź", "łódź", "lodz", "ŁÓDŹ zwykłe", "zwykle lodz", "b łódź"])
async def test_words_are_found_however_they_are_typed(db_session, anna, typed):
    """SQLite lowers the letters of English only, so `łódź` missed `Łódź`."""
    await _bring(db_session, anna, "A;Kraków;Nowe;1", "B;Łódź;Zwykłe;2")

    assert [flat.reference for flat in await _listed(db_session, anna, typed)] == ["B"]


async def test_a_corrected_listing_is_found_by_its_new_words_only(db_session, anna):
    await _bring(db_session, anna, "A;Kraków;Nowe;1")
    [flat] = await _listed(db_session, anna)
    await own_properties.update_own_property(
        flat.id, AgentPropertyUpdate(city="Łódź"), agent=anna, session=db_session
    )

    assert len(await _listed(db_session, anna, "lodz")) == 1
    assert await _listed(db_session, anna, "krakow") == []


async def test_listings_are_found_in_the_order_asked_and_only_the_agents_own(db_session, anna, ben):
    await _bring(db_session, anna, "A;Kraków;;1", "B;Łódź;;2")
    await _bring(db_session, ben, "C;Lublin;;3")
    a, b = (flat.id for flat in await _listed(db_session, anna))
    [c] = (flat.id for flat in await _listed(db_session, ben))

    found = await AgentPropertyRepository(db_session, anna.id).by_ids([b, c, a, b, "nothing"])

    assert [row.id for row in found] == [b, a]


async def test_a_file_that_is_too_large_is_not_read_to_the_end(db_session, anna, monkeypatch):
    monkeypatch.setattr(own_properties, "MAX_BYTES", 10)

    with pytest.raises(HTTPException) as refused:
        await _bring(db_session, anna, "A;Kraków;;1")

    assert refused.value.status_code == 413
    assert refused.value.detail["code"] == "too_large"  # type: ignore[index]


async def test_the_same_sheet_sent_twice_at_once_is_brought_once(db_session, anna, monkeypatch):
    """Both requests look before either has written. The database decides."""
    await _bring(db_session, anna, "A;Kraków;;1")

    async def saw_nothing_yet(self, keys):
        return {}

    monkeypatch.setattr(AgentPropertyRepository, "known", saw_nothing_yet)
    with pytest.raises(HTTPException) as refused:
        await _bring(db_session, anna, "A;Kraków;;1")

    assert refused.value.status_code == 409


async def test_a_correction_of_somebody_elses_listing_finds_nothing(db_session, anna, ben):
    await _bring(db_session, anna, "A;Kraków;;1")
    [flat] = await _listed(db_session, anna)
    change = AgentPropertyUpdate(price=2, floor=1)

    with pytest.raises(HTTPException) as refused:
        await own_properties.update_own_property(flat.id, change, agent=ben, session=db_session)
    changed = await own_properties.update_own_property(
        flat.id, change, agent=anna, session=db_session
    )

    assert refused.value.status_code == 404
    assert (changed.price, changed.floor, changed.city) == (2, 1, "Kraków")


async def test_the_life_of_a_link(db_session, anna, ben):
    await _bring(db_session, anna, "A;Kraków;Jasne;1", "B;Łódź;;2")
    ids = [flat.id for flat in await _listed(db_session, anna)]
    made = await shortlists.create_shortlist(
        ShortlistCreate(name=" Ewa ", property_ids=ids), agent=anna, session=db_session
    )
    assert (made.name, made.share_token, len(made.items)) == ("Ewa", None, 2)
    as_anna = {"agent": anna, "session": db_session}
    token = (await shortlists.share_shortlist(made.id, **as_anna)).share_token

    response = Response()
    seen = await shortlists.get_shared_shortlist(token, response, session=db_session)
    assert response.headers["cache-control"] == "no-store"
    assert [item.title for item in seen.items] == ["Jasne", None]
    for liked in (True, True, False, True):
        answer = await shortlists.react_to_shared_property(
            token, seen.items[0].id, Reaction(liked=liked), session=db_session
        )
        assert answer.liked is liked
    [line] = (await shortlists.list_shortlists(50, 0, **as_anna)).items
    assert (line.shared, line.property_count, line.liked_count) == (True, 2, 1)

    await shortlists.stop_sharing_shortlist(made.id, **as_anna)
    kept = await shortlists.get_shortlist(made.id, **as_anna)
    assert (kept.share_token, [item.liked for item in kept.items]) == (None, [True, False])
    closed: list[Any] = [
        lambda: shortlists.get_shared_shortlist(token, Response(), session=db_session),
        lambda: shortlists.react_to_shared_property(
            token, seen.items[0].id, Reaction(liked=False), session=db_session
        ),
        lambda: shortlists.get_shortlist(made.id, agent=ben, session=db_session),
        lambda: shortlists.create_shortlist(
            ShortlistCreate(name="x", property_ids=ids), agent=ben, session=db_session
        ),
    ]
    for ask in closed:
        with pytest.raises(HTTPException) as refused:
            await ask()
        assert refused.value.status_code == 404


async def test_who_sits_at_the_desk(db_session):
    user = await UserRepository(db_session).create("carl@example.com")
    with pytest.raises(HTTPException):
        await get_current_agent(user)

    assert (await become_agent(user=user, session=db_session)).role == "agent"

    assert await get_current_agent(user) is user
    for ask in (get_current_agent, lambda demo: become_agent(user=demo, session=db_session)):
        with pytest.raises(HTTPException) as refused:
            await ask(_get_demo_user())
        assert refused.value.status_code == 403


async def test_the_number_that_two_requests_want_at_once_goes_to_one(db_session, anna, monkeypatch):
    """Both looked before either has written. The database decides."""
    await _bring(db_session, anna, "A;Kraków;;1")

    async def saw_nothing_yet(self, key, than=None):
        return False

    monkeypatch.setattr(AgentPropertyRepository, "has_another", saw_nothing_yet)
    body = AgentPropertyCreate(
        city="Kraków", property_type="house", listing_type="sale", reference="A"
    )
    with pytest.raises(HTTPException) as refused:
        await own_properties.create_own_property(body, agent=anna, session=db_session)

    assert refused.value.status_code == 409


def test_a_blank_is_nothing_said_and_a_text_can_be_written_anywhere():
    change = AgentPropertyUpdate(title="  ", description="Jasne\r\nciche\x0b\x00", reference=" A ")

    assert change.model_dump(exclude_unset=True) == {
        "title": None,
        "description": "Jasne\nciche",
        "reference": "A",
    }
