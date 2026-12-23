"""The two pages that name the people of a team, and who may open them."""

from datetime import UTC, datetime, timedelta

import pytest

from api.routers import agent_analytics
from db.agency_repos import AgencyRepository
from db.models import AgentProfile, Deal, Lead

from .office import open_site

pytestmark = pytest.mark.asyncio

TEAM = ("/agent-analytics/top-performers", "/agent-analytics/needs-support")


@pytest.fixture
async def site(db_session):
    async with open_site(db_session, [agent_analytics.router]) as site:
        yield site


async def _deal(session, agent: str, days_ago: int) -> None:
    closed = datetime.now(UTC) - timedelta(days=days_ago)
    session.add(Lead(id=f"lead-{agent}", visitor_id=f"visitor-{agent}"))
    await session.flush()
    session.add(
        Deal(
            lead_id=f"lead-{agent}",
            agent_id=agent,
            property_id="flat-1",
            deal_type="sale",
            deal_value=500_000,
            status="closed",
            offer_submitted_at=closed,
            closed_at=closed,
        )
    )
    await session.flush()


@pytest.mark.parametrize("path", TEAM)
async def test_the_account_every_visitor_of_a_demo_shares_reads_no_names(site, path):
    site.people["olga"].email = "demo@example.com"

    assert (await site.as_("olga", "GET", path)).status_code == 403


@pytest.mark.parametrize("path", TEAM)
async def test_an_agent_who_gave_no_name_does_not_break_the_page(site, db_session, path):
    site.people["anna"].full_name = None
    db_session.add(AgentProfile(user_id="anna", is_verified=True))
    await db_session.flush()

    response = await site.as_("olga", "GET", path)

    assert response.status_code == 200, response.text
    assert "anna" in response.text


async def test_an_old_deal_is_so_many_days_ago(site, db_session):
    await _deal(db_session, "anna", days_ago=100)

    response = await site.as_("olga", "GET", TEAM[1])

    assert response.status_code == 200, response.text
    days = {row["agent_id"]: row["days_without_deal"] for row in response.json()["agents"]}
    assert days["anna"] == 100


@pytest.mark.parametrize("path", TEAM)
async def test_an_administrator_with_an_agency_reads_the_figures_of_the_agency(
    site, db_session, path
):
    """They are the one who opens it, so an owner is an administrator more often than not."""
    agencies = AgencyRepository(db_session)
    opened = await agencies.open("Dom i Klucz", "olga")
    await agencies.add(opened.agency_id, "anna", "agent")
    db_session.add(AgentProfile(user_id="ben", is_verified=True))
    await db_session.flush()

    response = await site.as_("olga", "GET", path)

    rows = next(value for value in response.json().values() if isinstance(value, list))
    assert {row["agent_id"] for row in rows} == {"olga", "anna"}
