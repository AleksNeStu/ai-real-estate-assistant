"""The rules of an agent's clients, one at a time and without the web around them."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from api.routers import agents, clients, own_properties, shortlists
from db.agency_repos import THE_AGENCY, AgencyRepository
from db.models import AgentInquiry, AgentProfile, Client, User, ViewingAppointment
from db.repositories import UserRepository
from db.schemas import (
    AgentInquiryCreate,
    AgentInquiryUpdate,
    ViewingAppointmentCreate,
    ViewingAppointmentUpdate,
)
from db.schemas.agents import AgentProfileCreate
from db.schemas.clients import (
    ClientAnswer,
    ClientCreate,
    ClientNoteCreate,
    ClientUpdate,
    ClientWants,
    NextStep,
    TodayResponse,
)
from db.schemas.workspace import AgentPropertyCreate, Reaction, ShortlistCreate
from services.account_data import export_account

TODAY = datetime.now(UTC).date()
TOMORROW = TODAY + timedelta(days=1)
CALL: dict[str, Any] = {"next_step": "Call about the loan", "next_on": TOMORROW}


class Desk:
    """One agent at work, with a page visitors write to."""

    def __init__(self, session: Any, agent: User, profile: AgentProfile):
        self.session, self.agent, self.profile = session, agent, profile
        self.me: dict[str, Any] = {"agent": agent, "session": session}

    async def add(self, name: str = "Ewa", **facts: Any) -> Any:
        return await clients.create_client(ClientCreate(name=name, **{**CALL, **facts}), **self.me)

    async def card(self, client_id: str) -> Any:
        return await clients.get_client(client_id, **self.me)

    async def names(self, q: str = "", status: Any = None) -> list[str]:
        found = await clients.list_clients(q=q, client_status=status, limit=50, offset=0, **self.me)
        return [client.name for client in found.items]

    async def today(self, day: date = TODAY, utc_offset: int = 0) -> TodayResponse:
        return await clients.get_today(day=day, utc_offset=utc_offset, **self.me)

    async def reasons(self, **when: Any) -> dict[str, list[str]]:
        items = (await self.today(**when)).items
        return {item.client.name: [reason.kind for reason in item.reasons] for item in items}

    async def is_written_to(self, name: str = "Jan", email: str = "jan@example.com") -> str:
        body = AgentInquiryCreate(
            name=name, email=email, phone="600 100 200", message="Is it free?"
        )
        sent = await agents.contact_agent(
            self.profile.id, body, MagicMock(), session=self.session, user=None, _limit=None
        )
        self.sent_and_kept = not self.session.in_transaction()
        return str(await self.session.scalar(select(AgentInquiry.client_id).filter_by(id=sent.id)))

    async def is_asked_for_a_viewing(self, moment: datetime, email: str = "jan@example.com") -> Any:
        body = ViewingAppointmentCreate(
            property_id="flat-1", proposed_datetime=moment, client_name="Jan", client_email=email
        )
        sent = await agents.schedule_viewing(
            self.profile.id, body, MagicMock(), session=self.session, user=None, _limit=None
        )
        return await self.session.get(ViewingAppointment, sent.id)


async def _desk(session: Any, email: str) -> Desk:
    agent = await UserRepository(session).create(email, role="agent")
    profile = AgentProfile(user_id=agent.id, user=agent)
    session.add(profile)
    await session.flush()
    return Desk(session, agent, profile)


@pytest.fixture
async def anna(db_session) -> Desk:
    return await _desk(db_session, "anna@example.com")


@pytest.fixture
async def ben(db_session) -> Desk:
    return await _desk(db_session, "ben@example.com")


# No open client without a day


@pytest.mark.parametrize(
    "step",
    [
        {},
        {"next_step": "Call"},
        {"next_on": TOMORROW},
        {"next_step": "  ", "next_on": TOMORROW},
        {"next_step": "Call", "next_on": TODAY - timedelta(days=2)},
        {"next_step": "Call", "next_on": TODAY + timedelta(days=40_000)},
    ],
)
def test_an_open_client_without_a_step_and_its_day_is_refused(step):
    for body in (NextStep, ClientAnswer):
        with pytest.raises(ValidationError):
            body(**step)
    with pytest.raises(ValidationError):
        ClientCreate(name="Ewa", **step)


async def test_the_database_refuses_it_as_well(db_session, anna):
    db_session.add(Client(user_id=anna.agent.id, name="Ewa"))

    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_one_that_ended_has_nothing_planned(anna):
    client = await anna.add()

    ended = await clients.plan_next_step(client.id, NextStep(status="won", **CALL), **anna.me)

    assert (ended.status, ended.next_step, ended.next_on) == ("won", None, None)


# A message makes a card


async def test_a_message_opens_a_card_for_today(anna):
    client = await anna.card(await anna.is_written_to())

    assert (client.name, client.email, client.phone) == ("Jan", "jan@example.com", "600 100 200")
    assert (client.status, client.next_step, client.next_on) == ("open", None, TODAY)
    assert [enquiry.message for enquiry in client.enquiries] == ["Is it free?"]


async def test_who_wrote_before_stays_on_one_card_and_cannot_change_it(anna):
    client = await anna.add(name="Jan Nowak", email="Jan@Example.com", phone="111")

    assert await anna.is_written_to(name="Somebody", email="jan@example.com") == client.id
    after = await anna.card(client.id)

    assert (after.name, after.phone, after.next_step) == ("Jan Nowak", "111", CALL["next_step"])
    assert after.enquiries[0].name == "Somebody"


async def test_a_client_who_comes_back_is_open_again(anna):
    client = await anna.add(email="jan@example.com", status="lost")

    await anna.is_written_to()
    after = await anna.card(client.id)

    assert (after.status, after.next_step, after.next_on) == ("open", None, TODAY)


async def test_a_message_to_one_agent_is_on_no_card_of_another(anna, ben):
    client = await anna.add(email="jan@example.com")

    assert await ben.is_written_to() != client.id
    assert (await anna.card(client.id)).enquiries == []


async def test_whoever_opens_a_page_for_visitors_has_the_workspace(db_session):
    carl = await UserRepository(db_session).create("carl@example.com", role="user")

    await agents.create_profile(AgentProfileCreate(), user=carl, session=db_session)

    assert carl.role == "agent"


# Today


async def test_the_list_has_each_client_once_with_every_reason(anna):
    now = datetime.now(UTC)
    await anna.add("Later", next_on=TOMORROW)
    await anna.add("Due", next_on=TODAY)
    await anna.add("Ended", status="won")
    await anna.is_written_to()
    await anna.is_asked_for_a_viewing(now + timedelta(days=3))

    assert await anna.reasons() == {"Jan": ["enquiry", "viewing_request"], "Due": ["step"]}
    today = await anna.today()
    assert (today.open_clients, today.next_on) == (3, TOMORROW)


async def test_who_waits_the_longest_comes_first(anna):
    late = await anna.add("Late", next_on=TODAY)
    row = await anna.session.get(Client, late.id)
    row.next_on = TODAY - timedelta(days=3)
    await anna.is_written_to("Second", "second@example.com")
    first = await anna.is_written_to("First", "first@example.com")
    card = await anna.card(first)
    enquiry = await anna.session.get(AgentInquiry, card.enquiries[0].id)
    enquiry.created_at = datetime.now(UTC) - timedelta(days=1)
    await anna.session.flush()

    items = (await anna.today()).items

    assert [item.client.name for item in items] == ["First", "Second", "Late"]
    assert items[-1].reasons[0].days_late == 3


async def test_a_viewing_is_on_the_list_of_the_day_it_is_where_the_agent_is(anna):
    client = await anna.add(email="jan@example.com")
    viewing = await anna.is_asked_for_a_viewing(datetime(2099, 6, 1, 23, 30, tzinfo=UTC))
    viewing.status, viewing.confirmed_datetime = "confirmed", viewing.proposed_datetime
    row = await anna.session.get(Client, client.id)
    row.status = "won"
    await anna.session.flush()

    assert await anna.reasons(day=date(2099, 6, 1)) == {"Ewa": ["viewing"]}
    assert await anna.reasons(day=date(2099, 6, 1), utc_offset=120) == {}
    assert await anna.reasons(day=date(2099, 6, 2), utc_offset=120) == {"Ewa": ["viewing"]}


async def test_a_viewing_answered_without_a_plan_leaves_the_client_on_the_list(anna):
    viewing = await anna.is_asked_for_a_viewing(datetime.now(UTC) + timedelta(days=5))
    assert await anna.reasons() == {"Jan": ["viewing_request"]}
    viewing.status = "cancelled"
    await anna.session.flush()

    assert await anna.reasons() == {"Jan": ["step"]}


async def test_an_answer_takes_the_messages_off_and_says_what_is_next(anna):
    client_id = await anna.is_written_to()
    await anna.is_written_to()

    card = await clients.answer_client(
        client_id, ClientAnswer(text="Dzień dobry", **CALL), **anna.me
    )

    assert {enquiry.status for enquiry in card.enquiries} == {"responded"}
    assert [(note.kind, note.text) for note in card.notes] == [("answer", "Dzień dobry")]
    assert card.next_on == TOMORROW
    assert await anna.reasons() == {}


# The card


async def test_clients_are_found_however_they_are_typed(anna):
    await anna.add("Żaneta Łoś", phone="+48 600-100-200", next_on=TOMORROW)
    await anna.add("Adam", email="adam@example.com", next_on=TODAY)
    await anna.add("Ola", status="lost")

    assert await anna.names() == ["Adam", "Żaneta Łoś", "Ola"]
    assert await anna.names("los zaneta") == ["Żaneta Łoś"]
    assert await anna.names("600100") == ["Żaneta Łoś"]
    assert await anna.names("ADAM@") == ["Adam"]
    assert await anna.names("%") == []
    assert await anna.names(status="lost") == ["Ola"]


async def test_a_correction_changes_what_it_names(anna):
    client = await anna.add(email="ewa@example.com", phone="1")

    after = await clients.update_client(client.id, ClientUpdate(email=" ", name="Ola"), **anna.me)

    assert (after.name, after.email, after.phone) == ("Ola", None, "1")
    with pytest.raises(ValidationError):
        ClientUpdate(name=None)


async def test_notes_come_and_go(anna):
    client = await anna.add(note="Has a dog")
    note = await clients.add_note(client.id, ClientNoteCreate(text="Two rooms"), **anna.me)
    assert [line.text for line in (await anna.card(client.id)).notes] == ["Two rooms", "Has a dog"]

    await clients.delete_note(client.id, note.id, **anna.me)

    assert [line.text for line in (await anna.card(client.id)).notes] == ["Has a dog"]
    with pytest.raises(HTTPException):
        await clients.delete_note(client.id, note.id, **anna.me)


async def test_a_deleted_client_takes_everything_they_sent(anna):
    client_id = await anna.is_written_to()
    await anna.is_asked_for_a_viewing(datetime.now(UTC) + timedelta(days=5))

    await clients.delete_client(client_id, **anna.me)

    for table in (AgentInquiry, ViewingAppointment, Client):
        assert (await anna.session.scalars(select(table.id))).all() == []
    with pytest.raises(HTTPException):
        await clients.delete_client(client_id, **anna.me)


async def test_an_agent_does_not_reach_the_client_of_another(anna, ben):
    client = await anna.add()

    with pytest.raises(HTTPException) as refused:
        await ben.card(client.id)

    assert refused.value.status_code == 404
    assert await ben.names() == []


async def test_the_account_has_a_limit(anna, monkeypatch):
    monkeypatch.setattr(clients, "MAX_CLIENTS", 1)
    await anna.add()

    with pytest.raises(HTTPException) as refused:
        await anna.add()

    assert refused.value.detail["code"] == "account_full"
    assert await anna.is_written_to(), "a visitor is never turned away by it"


async def test_the_clients_are_in_the_copy_of_an_account(anna):
    await anna.add(note="Has a dog")

    data = await export_account(anna.session, anna.agent)

    assert data["clients"][0]["name"] == "Ewa"
    assert data["client_notes"][0]["text"] == "Has a dog"


# What they look for


async def _flat(desk: Desk, title: str, price: float, **facts: Any) -> str:
    body = AgentPropertyCreate(
        **{
            "title": title,
            "city": "Kraków",
            "property_type": "apartment",
            "listing_type": "sale",
            "price": price,
            "currency": "PLN",
            **facts,
        }
    )
    return (await own_properties.create_own_property(body, **desk.me)).id


async def _found(desk: Desk, client_id: str) -> tuple[list[Any], list[Any]]:
    found = await clients.match_client(client_id, **desk.me)
    assert (found.matches_total, found.near_total) == (len(found.matches), len(found.near))
    return found.matches, found.near


async def test_nothing_is_offered_until_the_client_was_asked(anna):
    client = await anna.add()
    await _flat(anna, "Flat", 1)

    assert client.wants is None
    assert await _found(anna, client.id) == ([], [])


async def test_a_client_is_shown_what_fits_from_the_agent_and_from_colleagues(anna, ben):
    client = await anna.add()
    await _flat(anna, "Mine", 500_000)
    await _flat(anna, "A little more", 540_000)
    await _flat(anna, "Far too much", 900_000)
    await _flat(ben, "Of Ben", 400_000)
    wants = ClientWants(cities=["krakow"], max_price=500_000)

    after = await clients.set_wants(client.id, wants, **anna.me)
    matches, near = await _found(anna, client.id)
    assert after.wants == wants
    assert [match.property.title for match in matches] == ["Mine"]
    assert [(match.property.title, match.misses[0].by) for match in near] == [
        ("A little more", 40_000)
    ]

    ben.agent.full_name = "Ben"
    agency = AgencyRepository(anna.session)
    await agency.open("Dom", anna.agent.id)
    await agency.add(THE_AGENCY, ben.agent.id, "agent")
    matches, _ = await _found(anna, client.id)
    assert [(match.property.title, match.property.agent_name) for match in matches] == [
        ("Of Ben", "Ben"),
        ("Mine", None),
    ]


async def test_what_was_sent_and_liked_is_marked_and_a_yes_is_news_for_today(anna):
    client = await anna.add()
    flat = await _flat(anna, "Mine", 500_000)
    await clients.set_wants(client.id, ClientWants(), **anna.me)
    body = ShortlistCreate(name="Ewa", property_ids=[flat], client_id=client.id)
    made = await shortlists.create_shortlist(body, **anna.me)
    [match], _ = await _found(anna, client.id)
    assert (match.sent, match.liked) == (True, False)
    assert await anna.reasons() == {}

    link = await shortlists.share_shortlist(made.id, **anna.me)
    await shortlists.react_to_shared_property(
        link.share_token, made.items[0].id, Reaction(liked=True), session=anna.session
    )

    [match], _ = await _found(anna, client.id)
    assert match.liked
    [item] = (await anna.today()).items
    [reason] = item.reasons
    assert (reason.kind, reason.liked.name, reason.liked.liked_count) == ("liked", "Ewa", 1)
    [listed] = (await anna.card(client.id)).shortlists
    assert (listed.shared, listed.property_count, listed.liked_count) == (True, 1, 1)

    await clients.plan_next_step(client.id, NextStep(**CALL), **anna.me)
    assert await anna.reasons() == {}


async def test_a_shortlist_is_not_made_for_the_client_of_another(anna, ben):
    client = await ben.add()
    flat = await _flat(anna, "Mine", 1)

    with pytest.raises(HTTPException) as refused:
        await shortlists.create_shortlist(
            ShortlistCreate(name="Ewa", property_ids=[flat], client_id=client.id), **anna.me
        )

    assert refused.value.status_code == 404


async def test_the_shortlists_of_a_deleted_client_go_with_them(anna):
    client = await anna.add()
    flat = await _flat(anna, "Mine", 1)
    for client_id in (client.id, None):
        body = ShortlistCreate(name="Ewa", property_ids=[flat], client_id=client_id)
        await shortlists.create_shortlist(body, **anna.me)

    await clients.delete_client(client.id, **anna.me)

    left = await shortlists.list_shortlists(limit=50, offset=0, **anna.me)
    assert left.total == 1


# The list is read again the moment a request is answered


def _is_kept(session: Any) -> bool:
    """Whether another reader would see it: nothing is left for the end of the request."""
    return not session.in_transaction()


async def test_what_a_visitor_sends_is_kept_before_they_are_told(anna):
    await anna.session.commit()

    await anna.is_written_to()
    assert anna.sent_and_kept
    body = ViewingAppointmentCreate(
        property_id="flat-1",
        proposed_datetime=datetime.now(UTC) + timedelta(days=2),
        client_name="Jan",
        client_email="jan@example.com",
    )
    await agents.schedule_viewing(
        anna.profile.id, body, MagicMock(), session=anna.session, user=None, _limit=None
    )
    assert _is_kept(anna.session)


async def test_what_an_agent_answers_is_kept_before_the_list_is_read_again(anna):
    viewing = await anna.is_asked_for_a_viewing(datetime.now(UTC) + timedelta(days=2))
    client = await anna.card(await anna.is_written_to())
    me = {"user": anna.agent, "session": anna.session}

    await agents.update_appointment(
        viewing.id, ViewingAppointmentUpdate(status="confirmed"), MagicMock(), **me
    )
    assert _is_kept(anna.session)

    await agents.update_inquiry(
        client.enquiries[0].id, AgentInquiryUpdate(status="responded"), **me
    )
    assert _is_kept(anna.session)
