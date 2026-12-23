"""Somebody says they are an agent, and gets the tools of one - nothing more."""

from datetime import UTC, datetime
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient

from api.deps.auth import get_current_agent
from api.routers import agent_analytics, auth_jwt, profile
from api.routers.leads.privacy import DEMO_USER_ID
from db.database import get_db
from db.models import AgentProfile, Deal, Lead, User

pytestmark = pytest.mark.asyncio

ANNA = {
    "email": "anna@example.com",
    "password": "Shortlist2026",  # pragma: allowlist secret - made up for the test
    "consent_given": True,
}


@pytest.fixture
async def client(db_session):
    auth_jwt._auth_rate_limits.clear()
    app = FastAPI()
    for module in (auth_jwt, profile, agent_analytics):
        app.include_router(module.router)

    @app.get("/desk")
    async def desk(agent: Annotated[User, Depends(get_current_agent)]):
        return {"id": agent.id}

    app.dependency_overrides[get_db] = lambda: db_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        yield client
    auth_jwt._auth_rate_limits.clear()


async def _sign_up(client, **choice) -> dict:
    response = await client.post("/auth/register", json={**ANNA, **choice})
    assert response.status_code == 201, response.text
    return dict(response.json()["user"])


async def test_an_agent_signs_up_and_sits_down_at_the_desk(client):
    user = await _sign_up(client, role="agent")

    assert user["role"] == "agent"
    assert (await client.get("/desk")).json() == {"id": user["id"]}


async def test_what_the_answer_says_is_saved_before_it_is_given(client, db_session):
    """The next request of the browser is a tenth of a second away, on a connection of its own.

    An account that was saved after the answer was unknown to that request, and a new
    agent was asked to create an account.
    """
    user_id = (await _sign_up(client))["id"]
    await db_session.rollback()
    assert await db_session.get(User, user_id) is not None

    await client.post("/profile/become-agent")
    await db_session.rollback()
    db_session.expire_all()
    assert (await db_session.get(User, user_id)).role == "agent"


async def test_the_desk_is_not_for_everybody(client):
    assert (await client.get("/desk")).status_code == 401
    assert (await _sign_up(client))["role"] == "user"
    assert (await client.get("/desk")).status_code == 403


@pytest.mark.parametrize("role", ["admin", "superuser", "Agent", "", None])
async def test_no_other_role_can_be_asked_for(client, role):
    response = await client.post("/auth/register", json={**ANNA, "role": role})

    assert response.status_code == 422


async def test_an_account_from_before_becomes_an_agent_without_signing_in_again(client):
    await _sign_up(client)

    for _ in range(2):
        response = await client.post("/profile/become-agent")
        assert (response.status_code, response.json()["role"]) == (200, "agent")

    assert (await client.get("/desk")).status_code == 200


@pytest.mark.parametrize("role, status", [("admin", 200), ("superuser", 200), ("read_only", 403)])
async def test_nobody_loses_or_gains_another_role_by_asking(client, db_session, role, status):
    user = await db_session.get(User, (await _sign_up(client))["id"])
    user.role = role
    await db_session.flush()

    assert (await client.post("/profile/become-agent")).status_code == status
    assert user.role == role
    assert (await client.get("/desk")).status_code == status


async def test_the_account_every_visitor_of_a_demo_shares_is_no_agent(client, db_session):
    user = await db_session.get(User, (await _sign_up(client, role="agent"))["id"])
    user.email = "demo@example.com"
    await db_session.flush()

    assert (await client.get("/desk")).status_code == 403
    assert (await client.post("/profile/become-agent")).status_code == 403
    assert DEMO_USER_ID != user.id


async def test_saying_so_does_not_open_the_figures_of_the_office(client, db_session):
    """The averages are of the agents the office confirmed, and for them."""
    db_session.add(User(id="ben", email="ben@example.com", role="agent"))
    db_session.add(Lead(id="lead", visitor_id="visitor"))
    await db_session.flush()
    db_session.add(AgentProfile(user_id="ben", is_verified=True))
    now = datetime.now(UTC)
    db_session.add(
        Deal(
            lead_id="lead",
            agent_id="ben",
            property_id="flat-1",
            deal_type="sale",
            deal_value=900_000,
            status="closed",
            offer_submitted_at=now,
            closed_at=now,
        )
    )
    await db_session.flush()
    await _sign_up(client, role="agent")

    response = await client.get("/agent-analytics/me/comparison")

    assert response.status_code == 200, response.text
    seen = response.json()
    assert seen["agent_name"] == ""
    assert (seen["team_avg_revenue"], seen["team_avg_deals"]) == (0, 0)
    assert seen["rank_by_revenue"] in (0, None)
