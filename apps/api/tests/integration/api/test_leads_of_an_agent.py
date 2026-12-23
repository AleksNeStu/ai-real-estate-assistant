"""An agent works with the leads that are theirs now, and takes them away as a file."""

import csv
import io

import pytest

from api.routers import leads
from db.models import Lead

from .office import open_site

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def site(db_session):
    async with open_site(db_session, [leads.router]) as site:
        yield site


async def _lead(session, name: str, **facts) -> str:
    session.add(Lead(id=name, visitor_id=f"visitor-{name}", name=name, current_score=90, **facts))
    await session.flush()
    return name


async def _give(site, lead: str, agent: str, **choice) -> None:
    body = {"agent_id": agent, "is_primary": True, **choice}
    response = await site.as_("olga", "POST", f"/leads/{lead}/assign", json=body)
    assert response.status_code == 201, response.text


async def _seen(site, agent: str) -> dict[str, int]:
    """How often the agent meets a lead, page by page."""
    listed = (await site.as_(agent, "GET", "/leads")).json()
    return {
        "list": len(listed["items"]),
        "total": listed["total"],
        "high value": len((await site.as_(agent, "GET", "/leads/high-value")).json()),
        "funnel": (await site.as_(agent, "GET", "/leads/funnel")).json()["total_leads"],
    }


async def _file(site, agent: str) -> list[dict[str, str]]:
    response = await site.as_(agent, "GET", "/leads/export")
    assert response.status_code == 200, response.text
    return list(csv.DictReader(io.StringIO(response.text)))


async def test_a_lead_that_was_handed_over_leaves_the_agent_who_had_it(site, db_session):
    lead = await _lead(db_session, "ewa", email="ewa@example.com")

    await _give(site, lead, "anna")
    assert set((await _seen(site, "anna")).values()) == {1}

    await _give(site, lead, "ben")
    assert set((await _seen(site, "anna")).values()) == {0}
    assert set((await _seen(site, "ben")).values()) == {1}
    assert (await site.as_("anna", "GET", f"/leads/{lead}")).status_code == 403

    await _give(site, lead, "anna")
    assert set((await _seen(site, "anna")).values()) == {1}
    assert set((await _seen(site, "ben")).values()) == {0}


async def test_an_agent_takes_their_own_leads_away_and_nobody_elses(site, db_session):
    await _give(site, await _lead(db_session, "ewa"), "anna")
    await _give(site, await _lead(db_session, "jan"), "ben")

    assert [row["Name"] for row in await _file(site, "anna")] == ["ewa"]
    assert {row["Name"] for row in await _file(site, "olga")} == {"ewa", "jan"}
    assert (await site.as_("carl", "GET", "/leads/export")).status_code == 403


@pytest.mark.parametrize(
    "typed, written",
    [
        ('=HYPERLINK("http://evil.example")', '\'=HYPERLINK("http://evil.example")'),
        ("@SUM(A1)", "'@SUM(A1)"),
        ("+1+cmd|' /C calc'!A0", "'+1+cmd|' /C calc'!A0"),
        ("-2+3+A1", "'-2+3+A1"),
        ("\t=1", "'\t=1"),
        ("Ewa-Maria", "Ewa-Maria"),
    ],
)
async def test_what_a_visitor_typed_is_no_formula_in_the_file(site, db_session, typed, written):
    """A visitor fills in the name, and an agent opens the file in a spreadsheet."""
    lead = await _lead(db_session, "lead", phone="+48 600 100 200")
    row = await db_session.get(Lead, lead)
    # The browser of the visitor makes up their id, so that is typed as well.
    row.name = row.visitor_id = typed
    await _give(site, lead, "anna")

    [row] = await _file(site, "anna")

    assert (row["Name"], row["Visitor ID"]) == (written, written)
    assert row["Phone"] == "+48 600 100 200"
