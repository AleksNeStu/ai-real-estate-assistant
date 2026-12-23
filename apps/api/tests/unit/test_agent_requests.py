"""A visitor writes to an agent: the agent hears about it, and the answer goes back."""

import asyncio
from datetime import UTC, datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api.deps.auth import get_current_active_user
from api.routers import agents
from db.database import get_db
from db.models import AgentProfile, User
from notifications import agent_requests

pytestmark = pytest.mark.asyncio

MESSAGE = {
    "name": "Vera <b>Buyer</b>",
    "email": "vera@example.org",
    "phone": "+48 600 000 000",
    "property_id": "flat 1",
    "inquiry_type": "property",
    "message": "Is the flat still free? <script>alert(1)</script>",
}
WHEN = (datetime.now(UTC) + timedelta(days=3)).replace(hour=15, minute=30, second=0, microsecond=0)
VIEWING = {
    "property_id": "flat 1",
    "proposed_datetime": WHEN.isoformat(),
    "client_name": "Vera",
    "client_email": "vera@example.org",
}


class Mailbox:
    def __init__(self, broken: bool = False):
        self.sent: list[dict] = []
        self.broken = broken

    def send_email(self, **mail):
        if self.broken:
            raise RuntimeError("the mail server is down")
        self.sent.append(mail)
        return True


@pytest.fixture
def app(db_session):
    app = FastAPI()
    app.include_router(agents.router, prefix="/api/v1")
    app.dependency_overrides[get_db] = lambda: db_session
    return app


@pytest.fixture
async def client(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


@pytest.fixture
def mailbox(app, monkeypatch):
    app.state.email_enabled = True
    app.state.email_service = Mailbox()
    monkeypatch.delenv("LEAD_ALERT_EMAIL_TO", raising=False)
    return app.state.email_service


async def _agent(session, email: str = "anna@agency.test", **account) -> User:
    user = User(id="user-1", email=email, full_name="Anna Agent", is_active=True, **account)
    session.add(user)
    await session.flush()
    session.add(
        AgentProfile(id="agent-1", user_id=user.id, professional_email="office@agency.test")
    )
    await session.flush()
    return user


async def _post(client, path: str, body: dict, expected: int = 201) -> dict:
    response = await client.post(f"/api/v1/agents/agent-1/{path}", json=body)
    assert response.status_code == expected, response.text
    await _delivered()
    return dict(response.json())


async def _delivered() -> None:
    await asyncio.gather(*agent_requests.on_their_way)


async def test_the_agent_gets_the_message_and_can_simply_reply(db_session, client, mailbox):
    await _agent(db_session)

    await _post(client, "contact", MESSAGE)

    [mail] = mailbox.sent
    assert mail["to_email"] == "anna@agency.test"
    assert mail["headers"]["Reply-To"] == "vera@example.org"
    assert "Is the flat still free?" in mail["body"]
    assert "+48 600 000 000" in mail["body"]
    assert "/en/property/flat%201" in mail["body"]
    assert "/en/workspace/today" in mail["body"]


async def test_what_a_visitor_types_is_text_not_markup(db_session, client, mailbox):
    await _agent(db_session)

    await _post(client, "contact", {**MESSAGE, "name": "Vera\r\nBcc: all@x.test"})

    [mail] = mailbox.sent
    assert "<script>" not in mail["body"] and "&lt;script&gt;" in mail["body"]
    assert "\n" not in mail["subject"] and "\r" not in mail["subject"]


async def test_a_viewing_request_reaches_the_agent_with_its_time(db_session, client, mailbox):
    await _agent(db_session, language="pl")

    await _post(client, "schedule-viewing", VIEWING)

    [mail] = mailbox.sent
    assert mail["to_email"] == "anna@agency.test"
    assert WHEN.strftime("%Y-%m-%d %H:%M (UTC)") in mail["body"]
    assert "prezentac" in mail["subject"].lower()
    assert "/pl/workspace/today" in mail["body"]


async def test_the_time_is_told_in_the_agents_own_time_zone(db_session, client, mailbox):
    await _agent(db_session, timezone="Asia/Tokyo")

    await _post(client, "schedule-viewing", VIEWING)

    [mail] = mailbox.sent
    local = WHEN + timedelta(hours=9)
    assert local.strftime("%Y-%m-%d %H:%M (Asia/Tokyo)") in mail["body"]


async def test_a_time_with_an_offset_is_the_same_moment_after_it_was_stored(
    db_session, client, mailbox, viewing
):
    abroad = WHEN.astimezone(timezone(timedelta(hours=5)))
    asked = {**VIEWING, "proposed_datetime": abroad.isoformat()}

    stored = await _post(client, "schedule-viewing", asked)
    db_session.expunge_all()
    listed = (await client.get("/api/v1/agents/appointments")).json()["items"]

    assert {datetime.fromisoformat(row["proposed_datetime"]) for row in listed} == {WHEN}
    assert stored["id"] in [row["id"] for row in listed]


async def test_a_time_without_a_zone_is_read_as_utc(db_session, client, mailbox):
    await _agent(db_session)
    asked = {**VIEWING, "proposed_datetime": WHEN.replace(tzinfo=None).isoformat()}

    stored = await _post(client, "schedule-viewing", asked)

    assert datetime.fromisoformat(stored["proposed_datetime"]) == WHEN


@pytest.mark.parametrize("email", ["demo.agent3@realestate.demo", "demo@example.com"])
async def test_a_request_to_a_generated_agent_goes_to_the_operator(
    db_session, client, mailbox, monkeypatch, email
):
    await _agent(db_session, email)

    await _post(client, "contact", MESSAGE)
    assert mailbox.sent == [], "a generated address has no reader"

    monkeypatch.setenv("LEAD_ALERT_EMAIL_TO", "desk@operator.test")
    await _post(client, "contact", MESSAGE)
    assert [mail["to_email"] for mail in mailbox.sent] == ["desk@operator.test"]


async def test_a_dead_mail_server_does_not_lose_the_request(db_session, client, mailbox):
    await _agent(db_session)
    mailbox.broken = True

    stored = await _post(client, "contact", MESSAGE)

    assert stored["status"] == "new"


@pytest.fixture
async def viewing(db_session, app, client, mailbox) -> str:
    """A request for a viewing, waiting for the answer of the signed-in agent."""
    agent = await _agent(db_session)
    app.dependency_overrides[get_current_active_user] = lambda: agent
    viewing = await _post(client, "schedule-viewing", VIEWING)
    mailbox.sent.clear()
    return str(viewing["id"])


async def _answer(client, viewing: str, **body) -> dict:
    response = await client.patch(f"/api/v1/agents/appointments/{viewing}", json=body)
    assert response.status_code == 200, response.text
    await _delivered()
    return dict(response.json())


async def test_the_client_hears_that_the_viewing_is_confirmed(client, mailbox, viewing):
    answer = await _answer(client, viewing, status="confirmed")

    assert answer["confirmed_datetime"], "a confirmed viewing has a time"
    [mail] = mailbox.sent
    assert mail["to_email"] == "vera@example.org"
    assert mail["headers"]["Reply-To"] == "office@agency.test"
    assert "anna@agency.test" not in mail["body"], "the account address stays private"
    assert WHEN.strftime("%Y-%m-%d %H:%M (UTC)") in mail["body"]


async def test_the_client_hears_that_the_viewing_is_declined_and_why(client, mailbox, viewing):
    await _answer(client, viewing, status="cancelled", cancellation_reason="The flat is sold.")

    [mail] = mailbox.sent
    assert "The flat is sold." in mail["body"]


async def test_another_time_is_another_letter(client, mailbox, viewing):
    later = WHEN + timedelta(days=1)

    await _answer(client, viewing, status="confirmed")
    await _answer(client, viewing, confirmed_datetime=later.isoformat())

    assert len(mailbox.sent) == 2
    assert later.strftime("%Y-%m-%d %H:%M (UTC)") in mailbox.sent[1]["body"]


async def test_the_same_answer_twice_is_one_letter(client, mailbox, viewing):
    await _answer(client, viewing, status="confirmed")
    await _answer(client, viewing, status="confirmed")
    await _answer(client, viewing, notes="Bring the keys")

    assert len(mailbox.sent) == 1
