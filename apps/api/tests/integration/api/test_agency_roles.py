"""What every role may do, in one table.

`owner`, `agent` and `viewer` are the roles of an agency; `alone` is an agent who
is in none. Each row is one request, and the answer each of them gets.
"""

import io
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from PIL import Image

from api.routers import (
    agency,
    agent_analytics,
    agents,
    clients,
    deed_valuations,
    documents,
    favorites,
    leads,
    listing_photos,
    own_properties,
    saved_searches,
    shortlists,
)
from db.models import (
    AgentAssignment,
    AgentInquiry,
    AgentProfile,
    AgentProperty,
    AgentPropertyPhoto,
    Client,
    ClientNote,
    DeedValuation,
    DocumentDB,
    FavoriteDB,
    Lead,
    SavedSearchDB,
    Shortlist,
    User,
    ViewingAppointment,
)

from .office import open_site

pytestmark = pytest.mark.asyncio

ROLES = ("owner", "agent", "viewer", "alone")
ROUTERS = (
    agency,
    own_properties,
    listing_photos,
    shortlists,
    leads,
    agents,
    clients,
    deed_valuations,
    agent_analytics,
    documents,
    favorites,
    saved_searches,
)

PIXEL = io.BytesIO()
Image.new("RGB", (1, 1)).save(PIXEL, "PNG")
SHEET = "Miasto;Cena\nKraków;100000\n"
FILES = {
    "sheet": {
        "files": {"file": ("oferty.csv", SHEET.encode())},
        "data": {"listing_type": "sale", "currency": "PLN"},
    },
    "photo": {"files": {"file": ("a.png", PIXEL.getvalue())}},
}
DEAL = {
    "lead_id": "lead-{me}",
    "property_id": "flat-1",
    "deal_type": "sale",
    "deal_value": 500_000,
}

DEED = {
    "id": "d1",
    "address": "Długa, 1, Kraków",
    "sold_on": "2026-01-01",
    "area_sqm": 50,
    "price": 500_000,
    "price_per_sqm": 10_000,
}
STEP = {"next_step": "Call", "next_on": (datetime.now(UTC) + timedelta(days=1)).date().isoformat()}

# The request, and what an owner, an agent, a viewer and somebody alone get.
# `{me}` is whoever asks, `{colleague}` another agent of the agency.
MATRIX: list[tuple[str, Any, tuple[int, ...]]] = [
    # Their own listings
    ("GET /me/properties", None, (200, 200, 200, 200)),
    ("POST /me/properties/import", "sheet", (200, 200, 403, 200)),
    ("POST /me/properties/import/preview", "sheet", (200, 200, 403, 200)),
    (
        "POST /me/properties",
        {"city": "Kraków", "property_type": "house", "listing_type": "sale"},
        (201, 201, 403, 201),
    ),
    ("PATCH /me/properties/flat-{me}", {"price": 1}, (200, 200, 403, 200)),
    ("DELETE /me/properties/flat-{me}", None, (204, 204, 403, 204)),
    ("GET /me/properties/export?format=csv", None, (200, 200, 200, 200)),
    ("GET /me/properties/flat-{me}/photos/photo-{me}", None, (200, 200, 200, 200)),
    ("POST /me/properties/flat-{me}/photos", "photo", (201, 201, 403, 201)),
    ("PUT /me/properties/flat-{me}/photos", {"ids": ["photo-{me}"]}, (200, 200, 403, 200)),
    ("DELETE /me/properties/flat-{me}/photos/photo-{me}", None, (204, 204, 403, 204)),
    # The listings of the agency
    ("GET /agency/properties", None, (200, 200, 200, 404)),
    ("PATCH /me/properties/flat-{colleague}", {"price": 1}, (404, 404, 403, 404)),
    ("DELETE /me/properties/flat-{colleague}", None, (404, 404, 403, 404)),
    ("GET /me/properties/flat-{colleague}/photos/photo-{colleague}", None, (200, 200, 200, 404)),
    ("POST /me/properties/flat-{colleague}/photos", "photo", (404, 404, 403, 404)),
    ("DELETE /me/properties/flat-{colleague}/photos/photo-{colleague}", None, (404, 404, 403, 404)),
    # What an agent sends to a client
    ("GET /shortlists", None, (200, 200, 200, 200)),
    ("GET /shortlists/list-{me}", None, (200, 200, 200, 200)),
    (
        "POST /shortlists",
        {"name": "Ewa", "property_ids": ["flat-{me}"]},
        (201, 201, 403, 201),
    ),
    (
        "POST /shortlists",
        {"name": "Ewa", "property_ids": ["flat-{colleague}"], "client_id": "client-{me}"},
        (201, 201, 403, 404),
    ),
    (
        "POST /shortlists",
        {"name": "Ewa", "property_ids": ["flat-{me}"], "client_id": "client-{colleague}"},
        (404, 404, 403, 404),
    ),
    ("POST /shortlists/list-{me}/share", None, (200, 200, 403, 200)),
    ("DELETE /shortlists/list-{me}/share", None, (204, 204, 403, 204)),
    ("GET /shortlists/list-{colleague}", None, (404, 404, 404, 404)),
    # The clients: of nobody but their agent
    ("GET /me/today?day=2026-12-23", None, (200, 200, 200, 200)),
    ("GET /me/clients", None, (200, 200, 200, 200)),
    ("POST /me/clients", {"name": "Ewa", **STEP}, (201, 201, 403, 201)),
    ("GET /me/clients/client-{me}", None, (200, 200, 200, 200)),
    ("PATCH /me/clients/client-{me}", {"name": "Ola"}, (200, 200, 403, 200)),
    ("PUT /me/clients/client-{me}/next-step", STEP, (200, 200, 403, 200)),
    ("PUT /me/clients/client-{me}/wants", {"cities": ["Kraków"]}, (200, 200, 403, 200)),
    ("GET /me/clients/client-{me}/matches", None, (200, 200, 200, 200)),
    ("PUT /me/clients/client-{colleague}/wants", {"cities": []}, (404, 404, 403, 404)),
    ("GET /me/clients/client-{colleague}/matches", None, (404, 404, 404, 404)),
    ("POST /me/clients/client-{me}/answered", STEP, (200, 200, 403, 200)),
    ("POST /me/clients/client-{me}/notes", {"text": "Two rooms"}, (201, 201, 403, 201)),
    ("DELETE /me/clients/client-{me}/notes/note-{me}", None, (204, 204, 403, 204)),
    ("DELETE /me/clients/client-{me}", None, (204, 204, 403, 204)),
    ("GET /me/clients/client-{colleague}", None, (404, 404, 404, 404)),
    ("PATCH /me/clients/client-{colleague}", {"name": "Ola"}, (404, 404, 403, 404)),
    ("PUT /me/clients/client-{colleague}/next-step", STEP, (404, 404, 403, 404)),
    ("POST /me/clients/client-{colleague}/answered", STEP, (404, 404, 403, 404)),
    ("POST /me/clients/client-{colleague}/notes", {"text": "Hi"}, (404, 404, 403, 404)),
    ("DELETE /me/clients/client-{colleague}/notes/note-{colleague}", None, (404, 404, 403, 404)),
    ("DELETE /me/clients/client-{colleague}", None, (404, 404, 403, 404)),
    # Valuations, and the letterhead they go out under
    ("GET /me/valuations", None, (200, 200, 200, 200)),
    ("POST /me/valuations", {"city": "Kraków", "area_sqm": 50}, (201, 201, 403, 201)),
    ("GET /me/valuations/worth-{me}", None, (200, 200, 200, 200)),
    ("GET /me/valuations/worth-{me}/pdf", None, (200, 200, 200, 200)),
    ("PUT /me/valuations/worth-{me}/left-out/d1", {"reason": "A share"}, (200, 200, 403, 200)),
    ("DELETE /me/valuations/worth-{me}/left-out/d1", None, (200, 200, 403, 200)),
    ("POST /me/valuations/worth-{me}/share", None, (200, 200, 403, 200)),
    ("DELETE /me/valuations/worth-{me}/share", None, (200, 200, 403, 200)),
    ("DELETE /me/valuations/worth-{me}", None, (204, 204, 403, 204)),
    ("GET /me/valuations/worth-{colleague}", None, (404, 404, 404, 404)),
    ("GET /me/valuations/worth-{colleague}/pdf", None, (404, 404, 404, 404)),
    ("DELETE /me/valuations/worth-{colleague}", None, (404, 404, 403, 404)),
    ("GET /me/brand", None, (200, 200, 200, 200)),
    ("PUT /me/brand", {"company": "Dom"}, (200, 200, 403, 200)),
    ("PUT /me/brand/logo", "photo", (200, 200, 403, 200)),
    ("DELETE /me/brand/logo", None, (200, 200, 403, 200)),
    # The people who asked
    ("GET /leads", None, (200, 200, 200, 200)),
    ("GET /leads/export", None, (200, 200, 200, 200)),
    ("GET /leads/lead-{me}", None, (200, 200, 200, 200)),
    ("PATCH /leads/lead-{me}", {"name": "Ewa"}, (200, 200, 403, 200)),
    ("PATCH /leads/lead-{me}/status?status=contacted", None, (200, 200, 403, 200)),
    ("GET /leads/lead-{colleague}", None, (403, 403, 403, 403)),
    ("GET /agents/inquiries", None, (200, 200, 200, 200)),
    ("PATCH /agents/inquiries/inquiry-{me}", {"status": "read"}, (200, 200, 403, 200)),
    (
        "PATCH /agents/appointments/viewing-{me}",
        {"status": "cancelled"},
        (200, 200, 403, 200),
    ),
    ("POST /agent-analytics/deals", DEAL, (201, 201, 403, 201)),
    # The figures
    ("GET /agent-analytics/me", None, (200, 200, 200, 200)),
    ("GET /agent-analytics/me/comparison", None, (200, 200, 200, 200)),
    ("GET /agent-analytics/top-performers", None, (200, 403, 403, 403)),
    ("GET /agent-analytics/needs-support", None, (200, 403, 403, 403)),
    # What belongs to the account and not to the agency
    ("GET /documents", None, (200, 200, 200, 200)),
    ("DELETE /documents/file-{colleague}", None, (404, 404, 404, 404)),
    ("GET /favorites", None, (200, 200, 200, 200)),
    ("DELETE /favorites/favorite-{colleague}", None, (404, 404, 404, 404)),
    ("GET /saved-searches/search-{me}", None, (200, 200, 200, 200)),
    ("GET /saved-searches/search-{colleague}", None, (404, 404, 404, 404)),
    # The agency itself
    ("GET /agency", None, (200, 200, 200, 200)),
    ("POST /agency/invitations", {"role": "viewer"}, (201, 403, 403, 404)),
    ("PATCH /agency/members/member-{colleague}", {"role": "agent"}, (200, 403, 403, 404)),
    ("DELETE /agency/members/member-{colleague}", None, (204, 403, 403, 404)),
    (
        "POST /agency/members/member-{colleague}/hand-over",
        {"to": "member-agent"},
        (200, 403, 403, 404),
    ),
    (
        "POST /agency/members/member-{me}/hand-over",
        {"to": "member-{colleague}"},
        (200, 403, 403, 404),
    ),
    ("DELETE /agency/members/member-{me}", None, (409, 204, 204, 404)),
    ("DELETE /agency", None, (204, 403, 403, 404)),
]


async def _belongings(session, name: str) -> None:
    """One of everything an agent has."""
    now = datetime.now(UTC)
    session.add_all(
        [
            AgentProperty(id=f"flat-{name}", user_id=name, city="Kraków", details={}),
            Shortlist(id=f"list-{name}", user_id=name, name="Ewa"),
            Lead(id=f"lead-{name}", visitor_id=f"visitor-{name}", name="Ewa"),
            AgentProfile(id=f"profile-{name}", user_id=name),
            DeedValuation(
                id=f"worth-{name}",
                user_id=name,
                city="Kraków",
                area_sqm=50,
                valued_on=now.date(),
                deeds=[DEED],
            ),
            Client(id=f"client-{name}", user_id=name, name="Ewa", next_on=now.date()),
            FavoriteDB(id=f"favorite-{name}", user_id=name, property_id="flat-1"),
            SavedSearchDB(id=f"search-{name}", user_id=name, name="Kraków", filters={}),
            DocumentDB(
                id=f"file-{name}",
                user_id=name,
                filename="contract.pdf",
                original_filename="contract.pdf",
                file_type="application/pdf",
                file_size=1,
                storage_path=f"{name}.pdf",
            ),
        ]
    )
    await session.flush()
    session.add_all(
        [
            ClientNote(id=f"note-{name}", user_id=name, client_id=f"client-{name}", text="Hi"),
            AgentAssignment(lead_id=f"lead-{name}", agent_id=name, is_primary=True),
            AgentPropertyPhoto(
                id=f"photo-{name}",
                property_id=f"flat-{name}",
                width=1,
                height=1,
                size=2,
                large=b"x",
                small=b"x",
            ),
            AgentInquiry(
                id=f"inquiry-{name}",
                agent_id=f"profile-{name}",
                name="Ewa",
                email="ewa@example.com",
                inquiry_type="general",
                message="Hello",
            ),
            ViewingAppointment(
                id=f"viewing-{name}",
                agent_id=f"profile-{name}",
                client_name="Ewa",
                client_email="ewa@example.com",
                property_id="flat-1",
                proposed_datetime=now + timedelta(days=1),
            ),
        ]
    )
    await session.flush()


@pytest.fixture
async def office(db_session):
    """An agency with one person in every role, a colleague, and somebody outside it."""
    from db.agency_repos import AgencyRepository

    people = {"owner": "owner", "agent": "agent", "viewer": "viewer", "zoe": "agent"}
    async with open_site(db_session, [module.router for module in ROUTERS]) as site:
        for name in (*people, "alone"):
            site.people[name] = User(id=name, email=f"{name}@example.com", role="agent")
            db_session.add(site.people[name])
        await db_session.flush()
        repo = AgencyRepository(db_session)
        agency_id = (await repo.open("Dom i Klucz", "owner")).agency_id
        for name, role in people.items():
            if name != "owner":
                await repo.add(agency_id, name, role)
        for member in await repo.members(agency_id):
            member.id = f"member-{member.user_id}"
        for name in (*people, "alone"):
            await _belongings(db_session, name)
        db_session.expunge_all()
        yield site


def _filled(value, names: dict[str, str]):
    if isinstance(value, str):
        return value.format(**names)
    if isinstance(value, list):
        return [_filled(item, names) for item in value]
    if isinstance(value, dict):
        return {key: _filled(item, names) for key, item in value.items()}
    return value


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("request_line, body, answers", MATRIX, ids=[row[0] for row in MATRIX])
async def test_the_role_matrix(office, request_line, body, answers, role):
    names = {"me": role, "colleague": "zoe"}
    method, path = _filled(request_line, names).split(" ", 1)
    sent = FILES[body] if isinstance(body, str) else {"json": _filled(body, names)} if body else {}

    response = await office.as_(role, method, path, **sent)

    assert response.status_code == answers[ROLES.index(role)], response.text


async def test_an_owner_reads_the_figures_of_the_agency_and_of_nobody_else(office):
    needing = (await office.as_("owner", "GET", "/agent-analytics/needs-support")).json()
    best = (await office.as_("owner", "GET", "/agent-analytics/top-performers")).json()

    assert {row["agent_id"] for row in needing["agents"]} == {"owner", "agent", "zoe"}
    assert {row["agent_id"] for row in best["performers"]} == {"owner", "agent", "zoe"}


async def test_a_viewer_is_told_why(office):
    refused = await office.as_("viewer", "PATCH", "/me/properties/flat-viewer", json={"price": 1})

    assert refused.json()["detail"]["code"] == "viewer_reads_only"
