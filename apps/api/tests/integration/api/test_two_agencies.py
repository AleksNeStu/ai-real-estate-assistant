"""Two agencies on one installation: nobody of one learns anything of the other.

`WALK` is every request an agent, a viewer or an owner can make about people and
their work. The routes are taken from the application: one that is in none of the
three lists below fails the first test, and has to be put into one of them.
"""

import io
import re
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from types import ModuleType
from typing import Any

import pytest
from fastapi.routing import APIRoute
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import LargeBinary, select

import extensions
from api.dependencies import get_rag_qa_llm_details
from api.main import app
from api.routers import auth_jwt, esignatures
from core.security_utils import hash_fingerprint
from db.database import Base
from db.models import (
    Agency,
    AgencyInvitation,
    AgencyMember,
    AgentAssignment,
    AgentBrand,
    AgentInquiry,
    AgentListing,
    AgentProfile,
    AgentProperty,
    AgentPropertyPhoto,
    BuyerMemoryFact,
    Client,
    ClientNote,
    CMAReportDB,
    CollectionDB,
    Commission,
    Deal,
    DeedValuation,
    DocumentDB,
    DocumentTemplateDB,
    FavoriteDB,
    FilterPresetDB,
    KnowledgeChunk,
    Lead,
    LeadInteraction,
    LeadScore,
    MarketAnomaly,
    RankingConfig,
    SavedSearchDB,
    SearchEvent,
    SearchFeedback,
    Shortlist,
    ShortlistItem,
    SignatureRequestDB,
    TaskModelPreference,
    UserActivityEvent,
    ViewingAppointment,
)
from services.user_activity_service import hash_user_id

from .whole_site import WholeSite, whole_site

OURS = {"anna": "owner", "ben": "agent", "vera": "viewer"}
THEIRS = {"zoe": "owner", "zack": "agent", "zita": "viewer"}
OUR_WORD, THEIR_WORD = "Akacja", "Zorza"
OF_THEIRS = re.compile("|".join((THEIR_WORD, *THEIRS)), re.IGNORECASE)

# 409: they are in an agency already.
REFUSED = (403, 404, 409)
# What an owner is refused although it is about nobody else.
NOT_FOR_AN_OWNER = {
    "POST /agency",
    "POST /agency/join/preview",
    "POST /agents/profile",
    "GET /signatures/templates",
}

PIXEL = io.BytesIO()
Image.new("RGB", (1, 1)).save(PIXEL, "PNG")

NOW = datetime.now(UTC)
TODAY, TOMORROW = NOW.date().isoformat(), (NOW + timedelta(days=1)).date().isoformat()
PERIOD = f"period_start={TODAY}T00:00:00Z&period_end={TOMORROW}T00:00:00Z"
STEP = {"next_step": "Call", "next_on": TOMORROW}
SIGNERS = [{"email": "ewa@example.com", "name": "Ewa", "role": "tenant", "order": 1}]
FORM = {"data": {"listing_type": "sale", "currency": "PLN"}}
SHEET = {**FORM, "files": {"file": ("flats.csv", b"City;Price\nGdynia;100000\n")}}
THEIR_KEY = {
    **FORM,
    "data": {**FORM["data"], "update": "true"},
    "files": {"file": ("flats.csv", b"City;Price;Record key\nGdynia;1;flat-zoe\n")},
}

# `{me}` is whoever asks, `{other}` each person of the other agency in turn. A request
# that names `{other}` is refused; what the rest answer holds nothing of theirs.
WALK: list[tuple[str, Any]] = [
    # Listings and their photos
    ("GET /me/properties", None),
    ("GET /me/properties?q=zorza", None),
    ("GET /me/properties/export?format=csv", None),
    ("GET /me/properties/export?format=zip", None),
    ("GET /me/properties/flat-{me}/photos/photo-{me}?size=large", None),
    ("GET /me/properties/flat-{other}/photos/photo-{other}", None),
    ("GET /me/properties/flat-{me}/photos/photo-{other}", None),
    ("POST /me/properties/flat-{other}/photos", {"files": {"file": ("a.png", b"x")}}),
    ("PUT /me/properties/flat-{other}/photos", {"json": {"ids": ["photo-{other}"]}}),
    ("DELETE /me/properties/flat-{other}/photos/photo-{other}", None),
    ("DELETE /me/properties/flat-{me}/photos/photo-{other}", None),
    ("PATCH /me/properties/flat-{other}", {"json": {"price": 1}}),
    ("DELETE /me/properties/flat-{other}", None),
    ("POST /me/properties/import/preview", THEIR_KEY),
    ("POST /me/properties/import", THEIR_KEY),
    ("POST /me/properties/import", SHEET),
    (
        "POST /me/properties",
        {"json": {"city": "Gdynia", "property_type": "house", "listing_type": "sale"}},
    ),
    # Shortlists
    ("GET /shortlists", None),
    ("GET /shortlists/list-{me}", None),
    ("GET /shortlists/list-{other}", None),
    ("POST /shortlists", {"json": {"name": "Ewa", "property_ids": ["flat-{me}"]}}),
    ("POST /shortlists", {"json": {"name": "Ewa", "property_ids": ["flat-{me}", "flat-{other}"]}}),
    (
        "POST /shortlists",
        {"json": {"name": "Ewa", "property_ids": ["flat-{me}"], "client_id": "client-{other}"}},
    ),
    ("POST /shortlists/list-{other}/share", None),
    ("DELETE /shortlists/list-{other}/share", None),
    ("GET /shortlists/shared/link-{me}", None),
    ("GET /shortlists/shared/link-{me}/photos/photo-{other}", None),
    ("PUT /shortlists/shared/link-{me}/items/item-{other}", {"json": {"liked": True}}),
    # The agency
    ("GET /agency", None),
    ("GET /agency/properties", None),
    ("GET /agency/properties?q=zorza", None),
    ("PATCH /agency/members/member-{other}", {"json": {"role": "viewer"}}),
    ("DELETE /agency/members/member-{other}", None),
    ("POST /agency/members/member-{other}/hand-over", {"json": {"to": "member-{me}"}}),
    ("POST /agency/members/member-{me}/hand-over", {"json": {"to": "member-{other}"}}),
    ("POST /agency/members/member-ben/hand-over", {"json": {"to": "member-anna"}}),
    ("POST /agency/invitations", {"json": {"role": "viewer"}}),
    ("DELETE /agency/invitations/link-of-{other}", None),
    ("POST /agency", {"json": {"name": "Another"}}),
    ("POST /agency/join", {"json": {"token": "link-of-{other}"}}),
    # Whoever holds a link is told what it opens, so this one asks without one.
    ("POST /agency/join/preview", {"json": {"token": "no-link"}}),
    # Clients, and what waits today
    (f"GET /me/today?day={TODAY}", None),
    ("GET /me/clients", None),
    ("GET /me/clients?q=zorza", None),
    ("POST /me/clients", {"json": {"name": "Ola", **STEP}}),
    ("GET /me/clients/client-{me}", None),
    ("GET /me/clients/client-{me}/matches", None),
    ("GET /me/clients/client-{other}", None),
    ("GET /me/clients/client-{other}/matches", None),
    ("PATCH /me/clients/client-{other}", {"json": {"name": "Ola"}}),
    ("PUT /me/clients/client-{other}/next-step", {"json": STEP}),
    ("PUT /me/clients/client-{other}/wants", {"json": {"cities": []}}),
    ("POST /me/clients/client-{other}/answered", {"json": STEP}),
    ("POST /me/clients/client-{other}/notes", {"json": {"text": "Hi"}}),
    ("DELETE /me/clients/client-{other}/notes/note-{other}", None),
    ("DELETE /me/clients/client-{me}/notes/note-{other}", None),
    ("DELETE /me/clients/client-{other}", None),
    # Price analyses, and the letterhead
    ("GET /me/valuations", None),
    ("GET /me/valuations/worth-{me}", None),
    ("GET /me/valuations/worth-{me}/pdf", None),
    ("GET /me/valuations/worth-{other}", None),
    ("GET /me/valuations/worth-{other}/pdf", None),
    ("POST /me/valuations", {"json": {"city": "Gdynia", "area_sqm": 50}}),
    ("PUT /me/valuations/worth-{other}/left-out/d1", {"json": {"reason": "A share"}}),
    ("DELETE /me/valuations/worth-{other}/left-out/d1", None),
    ("POST /me/valuations/worth-{other}/share", None),
    ("DELETE /me/valuations/worth-{other}/share", None),
    ("DELETE /me/valuations/worth-{other}", None),
    ("GET /me/brand", None),
    ("PUT /me/brand", {"json": {"company": "Dom"}}),
    ("PUT /me/brand/logo", {"files": {"file": ("a.png", PIXEL.getvalue())}}),
    ("DELETE /me/brand/logo", None),
    ("GET /valuations/shared/worth-link-{me}", None),
    ("GET /valuations/shared/worth-link-{me}/pdf", None),
    ("GET /cma", None),
    ("GET /cma/cma-{me}", None),
    ("GET /cma/cma-{me}/pdf", None),
    ("GET /cma/cma-{other}", None),
    ("GET /cma/cma-{other}/pdf", None),
    ("POST /cma/cma-{other}/share", None),
    ("DELETE /cma/cma-{other}/share", None),
    ("DELETE /cma/cma-{other}", None),
    ("GET /cma/shared/cma-link-{me}", None),
    # The people who asked
    ("GET /leads", None),
    ("GET /leads/high-value?threshold=0", None),
    ("GET /leads/export", None),
    ("GET /leads/funnel", None),
    ("GET /leads/funnel?agent_id=zoe", None),
    ("GET /leads/lead-{me}", None),
    ("GET /leads/lead-{me}/score", None),
    ("GET /leads/lead-{other}", None),
    ("GET /leads/lead-{other}/score", None),
    ("PATCH /leads/lead-{other}", {"json": {"name": "Ola"}}),
    ("PATCH /leads/lead-{other}/status?status=lost", None),
    ("GET /agents/profile", None),
    ("POST /agents/profile", {"json": {"agency_name": "Dom"}}),
    ("PATCH /agents/profile", {"json": {"bio": "Homes"}}),
    ("GET /agents/inquiries", None),
    ("PATCH /agents/inquiries/inquiry-{other}", {"json": {"status": "read"}}),
    ("GET /agents/appointments", None),
    ("PATCH /agents/appointments/viewing-{other}", {"json": {"status": "cancelled"}}),
    # The figures
    (f"GET /agent-analytics/me?{PERIOD}", None),
    (f"GET /agent-analytics/me/comparison?{PERIOD}", None),
    ("GET /agent-analytics/me/trends", None),
    ("GET /agent-analytics/me/insights", None),
    ("GET /agent-analytics/me/goals", None),
    ("GET /agent-analytics/top-performers?metric=revenue", None),
    ("GET /agent-analytics/needs-support", None),
    ("GET /agent-analytics/deals", None),
    ("GET /agent-analytics/deals/deal-{me}", None),
    ("GET /agent-analytics/deals/deal-{other}", None),
    ("PATCH /agent-analytics/deals/deal-{other}", {"json": {"notes": "Mine"}}),
    (
        "POST /agent-analytics/deals",
        {
            "json": {
                "lead_id": "lead-{other}",
                "property_id": "flat-{me}",
                "deal_type": "sale",
                "deal_value": 1,
            }
        },
    ),
    (f"GET /user-activity/summary?{PERIOD}", None),
    (f"GET /user-activity/trends?{PERIOD}", None),
    (f"GET /user-activity/export?{PERIOD}", None),
    # Papers
    ("GET /documents", None),
    ("GET /documents?search_query=zorza", None),
    ("GET /documents/expiring", None),
    ("GET /documents/file-{other}", None),
    ("PATCH /documents/file-{other}", {"json": {"description": "Mine"}}),
    ("DELETE /documents/file-{other}", None),
    ("GET /signatures", None),
    ("GET /signatures/request-{me}", None),
    ("GET /signatures/request-{other}", None),
    ("POST /signatures/request-{other}/cancel", None),
    ("POST /signatures/request-{other}/reminder", None),
    ("GET /signatures/request-{other}/download", None),
    (
        "POST /signatures/request",
        {"json": {"title": "Rent", "document_id": "file-{other}", "signers": SIGNERS}},
    ),
    (
        "POST /signatures/request",
        {"json": {"title": "Rent", "template_id": "template-{other}", "signers": SIGNERS}},
    ),
    ("GET /signatures/templates", None),
    ("GET /signatures/templates/template-{me}", None),
    ("GET /signatures/templates/template-{other}", None),
    (
        "POST /signatures/templates",
        {"json": {"name": "Rent", "template_type": "custom", "content": "Hi"}},
    ),
    ("PUT /signatures/templates/template-{other}", {"json": {"name": "Mine"}}),
    ("DELETE /signatures/templates/template-{other}", None),
    ("POST /rag/qa", {"json": {"question": "Zorza"}}),
    # What belongs to an account
    ("GET /favorites", None),
    ("GET /favorites/ids", None),
    ("GET /favorites/check/home-{me}", None),
    ("GET /favorites/favorite-{me}", None),
    ("GET /favorites/favorite-{other}", None),
    ("PATCH /favorites/favorite-{other}", {"json": {"notes": "Mine"}}),
    ("PATCH /favorites/favorite-{me}", {"json": {"collection_id": "folder-{other}"}}),
    ("POST /favorites", {"json": {"property_id": "home", "collection_id": "folder-{other}"}}),
    ("POST /favorites/favorite-{me}/move/folder-{other}", None),
    ("POST /favorites/favorite-{other}/move/folder-{me}", None),
    ("DELETE /favorites/favorite-{other}", None),
    ("DELETE /favorites/by-property/home-{other}", None),
    ("GET /collections", None),
    ("GET /collections/default", None),
    ("GET /collections/folder-{me}", None),
    ("GET /collections/folder-{other}", None),
    ("POST /collections", {"json": {"name": "More"}}),
    ("PUT /collections/folder-{other}", {"json": {"name": "Mine"}}),
    ("DELETE /collections/folder-{other}", None),
    ("GET /saved-searches", None),
    ("GET /saved-searches/search-{me}", None),
    ("GET /saved-searches/search-{other}", None),
    ("POST /saved-searches", {"json": {"name": "Gdynia"}}),
    ("PATCH /saved-searches/search-{other}", {"json": {"name": "Mine"}}),
    ("POST /saved-searches/search-{other}/toggle-alert?enabled=false", None),
    ("POST /saved-searches/search-{other}/use", None),
    ("DELETE /saved-searches/search-{other}", None),
    ("GET /filter-presets", None),
    ("GET /filter-presets/default", None),
    ("GET /filter-presets/preset-{me}", None),
    ("GET /filter-presets/preset-{other}", None),
    ("POST /filter-presets", {"json": {"name": "Gdynia"}}),
    ("PATCH /filter-presets/preset-{other}", {"json": {"name": "Mine"}}),
    ("POST /filter-presets/preset-{other}/use", None),
    ("POST /filter-presets/preset-{other}/set-default", None),
    ("DELETE /filter-presets/preset-{other}", None),
    ("GET /model-preferences", None),
    ("GET /model-preferences/search", None),
    (
        "POST /model-preferences",
        {"json": {"task_type": "chat", "provider": "ollama", "model_name": "llama3"}},
    ),
    ("PUT /model-preferences/model-{other}", {"json": {"model_name": "llama3"}}),
    ("DELETE /model-preferences/model-{other}", None),
    ("GET /settings/notifications", None),
    ("GET /settings/model-preferences", None),
    ("GET /me/buyer-memory", None),
    ("GET /profile", None),
    ("GET /profile/export", None),
    ("PUT /profile", {"json": {"bio": "Homes"}}),
    ("PUT /profile/privacy", {"json": {"profile_visible": True}}),
    ("POST /profile/become-agent", None),
    # The warnings of the market, which say who put one away
    ("GET /anomalies", None),
    ("GET /anomalies/warning", None),
    ("GET /anomalies/stats", None),
    # What cannot be taken back, last
    ("DELETE /me/buyer-memory", None),
    ("POST /rag/reset", None),
    ("DELETE /agency/invitations/link-of-{me}", None),
    ("DELETE /agency/members/member-vera", None),
    ("DELETE /agency", None),
    ("DELETE /profile", {"json": {"email": "{me}@example.com"}}),
]

# Whoever runs the installation, and nobody of an agency.
ADMINISTRATOR = """
GET /admin/version
POST /admin/ingest
POST /admin/excel/sheets
POST /admin/excel/sheets/upload
POST /admin/ingest/upload
POST /admin/reindex
GET /admin/health
GET /admin/metrics
GET /admin/metrics/latency
GET /admin/dashboard
GET /admin/notifications-stats
GET /admin/portals
POST /admin/portals/fetch
GET /audit
GET /audit/verify
GET /audit/{entry_id}
GET /data-sources
POST /data-sources
GET /data-sources/{source_id}
PATCH /data-sources/{source_id}
DELETE /data-sources/{source_id}
POST /data-sources/test
POST /data-sources/{source_id}/sync
GET /data-sources/{source_id}/history
POST /bulk-jobs/import
POST /bulk-jobs/export
GET /bulk-jobs
GET /bulk-jobs/{job_id}
DELETE /bulk-jobs/{job_id}
POST /bulk-jobs/{job_id}/cancel
GET /mcp/allowlist
POST /mcp/allowlist
DELETE /mcp/allowlist/{name}
GET /mcp/allowlist/violations
DELETE /mcp/allowlist/violations
POST /mcp/allowlist/reload
GET /mcp/connectors
GET /mcp/connectors/{name}
GET /mcp/connectors/{name}/health
GET /mcp/health
GET /admin/mcp/audit
GET /admin/mcp/audit/storage
POST /admin/mcp/audit/cleanup
GET /admin/mcp/audit/request/{request_id}
GET /admin/mcp/audit/connector/{connector_name}
POST /ranking/configs
PATCH /ranking/configs/{config_id}
DELETE /ranking/configs/{config_id}
POST /ranking/configs/{config_id}/activate
POST /leads/bulk/assign
POST /leads/bulk/status
POST /leads/{lead_id}/assign
DELETE /leads/{lead_id}
POST /leads/scores/recalculate
GET /leads/scores/statistics
GET /user-activity/admin/summary
GET /user-activity/admin/trends
POST /auth/admin/unlock-account
""".split("\n")

# The same for every visitor of the site, or made of what the request itself brings.
EVERYBODY = {
    "the service, and how it is": """
GET /docs
GET /docs/oauth2-redirect
GET /redoc
GET /openapi.json
GET /metrics
GET /health
GET /health/detailed
GET /health/ready
GET /health/live
GET /ready
GET /monitoring/overview
POST /monitoring/test-alert
GET /capabilities
GET /meta/repo
GET /verify-auth
GET /settings/models
GET /settings/models/live
GET /settings/test-runtime
GET /settings/demo
POST /settings/demo
GET /model-preferences/system/defaults
GET /model-preferences/system/cost-estimate
GET /ranking/configs
GET /ranking/configs/active
GET /ranking/configs/weights
GET /ranking/configs/{config_id}
GET /prompt-templates
POST /prompt-templates/apply
""",
    "a sign-in: the person themselves": """
POST /auth/request-code
POST /auth/verify-code
GET /auth/session
POST /auth/register
POST /auth/login
POST /auth/logout
POST /auth/refresh
GET /auth/me
POST /auth/verify-email
POST /auth/resend-verification
POST /auth/forgot-password
POST /auth/reset-password
GET /auth/oauth/google
GET /auth/oauth/apple
GET /auth/oauth/callback
GET /auth/oauth/{provider}
POST /auth/magic-link
GET /auth/magic-link/verify
POST /auth/magic-link/verify
GET /auth/sessions
DELETE /auth/sessions
DELETE /auth/sessions/{session_id}
""",
    "the catalogue and the register, which hold no listing of an agent": """
POST /search
POST /chat
POST /chat/free
POST /export/properties
GET /places
GET /places/{city}
GET /places/{city}/{district}
GET /catalogue/cities/{city}/sales
GET /catalogue/stats
GET /properties
GET /properties/{property_id}
GET /properties/{property_id}/price-history
GET /properties/{property_id}/related
GET /market/price-history/{property_id}
GET /market/trends
GET /market/indicators
GET /market/compare
GET /market/area/{city}
GET /anomalies/stream
GET /valuations/accuracy
GET /valuations/coverage
POST /cma/comparables/{property_id}
POST /cma/generate
POST /investment/report
POST /investment/analyze
POST /investment/analyze/advanced
GET /tools
POST /tools/mortgage-calculator
POST /tools/tco-calculator
POST /tools/tco-comparison
GET /tools/tco-location-defaults
GET /tools/tco-available-locations
POST /tools/investment-analysis
POST /tools/advanced-investment-analysis
POST /tools/portfolio-analysis
POST /tools/rent-vs-buy
POST /tools/neighborhood-quality
POST /tools/compare-properties
POST /tools/price-analysis
POST /tools/location-analysis
POST /tools/valuation
POST /tools/legal-check
POST /tools/enrich-address
POST /tools/crm-sync-contact
POST /tools/commute-time
POST /tools/commute-ranking
POST /tools/commute
POST /tools/generate-listing
POST /tools/negotiate
POST /tools/price-forecast
POST /tools/neighborhood-summary
""",
    "the page an agent publishes, and the forms a visitor sends": """
GET /agents
GET /agents/{agent_id}
GET /agents/{agent_id}/listings
POST /agents/{agent_id}/contact
POST /agents/{agent_id}/schedule-viewing
POST /leads
POST /leads/visitor
POST /leads/track
POST /leads/scores
POST /analytics/outbound
POST /feedback/rating
GET /feedback/metrics/relevance
POST /webhooks/esignatures/hellosign
POST /settings/notifications/unsubscribe/{token}
""",
    "a write into the account of whoever asks, which answers with what was sent": """
PUT /settings/notifications
POST /settings/notifications/test
PUT /settings/model-preferences
POST /anomalies/{anomaly_id}/dismiss
POST /documents
POST /rag/upload
POST /profile/avatar
DELETE /profile/avatar
""",
    "nothing: another route is declared before it and answers": """
GET /signatures/templates
""",
}


def _routes() -> Iterator[Any]:
    """Every route in the order the application tries them, the sign-in included."""
    for route in app.routes:
        contexts = getattr(route, "effective_route_contexts", None)
        yield from contexts() if contexts else [route]


def _short(path: str) -> str:
    return path.removeprefix("/api/v1")


def _routes_of_the_application() -> set[str]:
    found = {
        f"{method} {_short(route.path)}"
        for route in _routes()
        # Another test may have added one of its own to the application.
        if not getattr(route.endpoint, "__module__", "").startswith("tests.")
        for method in set(route.methods or ()) - {"HEAD", "OPTIONS"}
    }
    # Mounted only where the sign-in with a password is on.
    return found | {
        f"{method} {route.path}"
        for route in auth_jwt.router.routes
        if isinstance(route, APIRoute)
        for method in set(route.methods or ()) - {"HEAD", "OPTIONS"}
    }


def _route_of(request_line: str) -> str:
    """The route that answers this request."""
    method, path = request_line.split(" ", 1)
    path = f"/api/v1{path.split('?')[0]}"
    for route in _routes():
        if method in route.methods and route.path_regex.match(path):
            return f"{method} {_short(route.path)}"
    raise LookupError(request_line)


def _listed(lines: str | list[str]) -> set[str]:
    return set(filter(None, lines.split("\n") if isinstance(lines, str) else lines))


def test_every_route_is_in_one_of_the_lists():
    walked = {_route_of(line) for line, _ in WALK}
    lists = [walked, _listed(ADMINISTRATOR), *(_listed(lines) for lines in EVERYBODY.values())]
    known = set().union(*lists)

    assert _routes_of_the_application() - known == set(), "say who sees what this route answers"
    assert known - _routes_of_the_application() == set(), "there is no such route any more"
    assert sum(map(len, lists)) == len(known), "a route is in two lists"


async def _belongings(session: Any, name: str, word: str) -> None:
    """One of everything somebody of an agency has, with a word that says whose it is."""
    session.add_all(
        [
            AgentProperty(
                id=f"flat-{name}",
                user_id=name,
                reference=f"{word}-1",
                title=f"{word} flat",
                city=f"{word}grad",
                address=f"{word} 1",
                price=500_000,
                currency="PLN",
                details={},
            ),
            Client(
                id=f"client-{name}",
                user_id=name,
                name=f"{word} client",
                email=f"{word}@example.com",
                next_step=f"{word} call",
                next_on=NOW.date(),
                wants={"listing_type": "sale", "cities": []},
            ),
            Lead(
                id=f"lead-{name}",
                visitor_id=f"visitor-{name}",
                name=f"{word} lead",
                email=f"{name}.lead@example.com",
                source=word,
                current_score=90,
            ),
            AgentProfile(
                id=f"profile-{name}", user_id=name, agency_name=f"{word} homes", is_verified=True
            ),
            AgentBrand(user_id=name, company=f"{word} homes"),
            DeedValuation(
                id=f"worth-{name}",
                user_id=name,
                city=f"{word}grad",
                street=word,
                area_sqm=50,
                valued_on=NOW.date(),
                deeds=[],
                share_token=f"worth-link-{name}",
            ),
            CMAReportDB(
                id=f"cma-{name}",
                user_id=name,
                subject_property_id="home",
                subject_data={"id": "home", "city": f"{word}grad"},
                comparables=[],
                valuation={
                    "estimated_value": 1,
                    "value_range_low": 1,
                    "value_range_high": 1,
                    "confidence_score": 1,
                    "price_per_sqm": 1,
                    "comparables_count": 0,
                },
                share_token=f"cma-link-{name}",
            ),
            DocumentDB(
                id=f"file-{name}",
                user_id=name,
                filename=f"{word}.pdf",
                original_filename=f"{word}.pdf",
                file_type="application/pdf",
                file_size=1,
                storage_path=f"{name}.pdf",
                expiry_date=NOW + timedelta(days=3),
            ),
            DocumentTemplateDB(
                id=f"template-{name}",
                user_id=name,
                name=f"{word} lease",
                template_type="custom",
                content=word,
                is_default=True,
            ),
            CollectionDB(id=f"folder-{name}", user_id=name, name=f"{word} folder"),
            SavedSearchDB(id=f"search-{name}", user_id=name, name=word, filters={"city": word}),
            FilterPresetDB(
                id=f"preset-{name}", user_id=name, name=word, filters={}, is_default=True
            ),
            BuyerMemoryFact(user_id=name, kind="budget", content=f"{word} money"),
            KnowledgeChunk(user_id=name, source=f"{word}.txt", position=0, text=f"{word} text"),
            TaskModelPreference(
                id=f"model-{name}",
                user_id=name,
                task_type="search",
                provider="ollama",
                model_name=word,
            ),
            SearchEvent(
                id=f"event-{name}",
                session_id=name,
                user_id=name,
                ranking_config_id="none",
                query=word,
                filters={"city": f"{word}grad"},
                results_count=1,
                processing_time_ms=7,
                search_timestamp=NOW,
            ),
            UserActivityEvent(
                user_id_hash=hash_user_id(name),
                session_id=name,
                event_type="tool_use",
                event_category="tool",
                event_data={"tool_name": word},
                event_timestamp=NOW,
            ),
            SearchFeedback(search_query=word, property_id="home", rating=5, user_id=name),
        ]
    )
    await session.flush()
    session.add_all(
        [
            AgentPropertyPhoto(
                id=f"photo-{name}",
                property_id=f"flat-{name}",
                width=1,
                height=1,
                size=2,
                large=word.encode(),
                small=word.encode(),
            ),
            Shortlist(
                id=f"list-{name}",
                user_id=name,
                name=f"{word} list",
                client_id=f"client-{name}",
                share_token=f"link-{name}",
            ),
            ClientNote(id=f"note-{name}", user_id=name, client_id=f"client-{name}", text=word),
            AgentAssignment(
                lead_id=f"lead-{name}", agent_id=name, is_primary=True, assigned_at=NOW, notes=word
            ),
            LeadScore(
                lead_id=f"lead-{name}",
                total_score=90,
                search_activity_score=90,
                engagement_score=90,
                intent_score=90,
                score_factors={word: 1},
                recommendations=[word],
            ),
            LeadInteraction(
                lead_id=f"lead-{name}",
                interaction_type="view",
                search_query=word,
                interaction_metadata={"locale": "pl"},
                created_at=NOW,
            ),
            AgentListing(agent_id=f"profile-{name}", property_id="home"),
            AgentInquiry(
                id=f"inquiry-{name}",
                agent_id=f"profile-{name}",
                client_id=f"client-{name}",
                name=f"{word} visitor",
                email="ewa@example.com",
                inquiry_type="general",
                message=word,
            ),
            ViewingAppointment(
                id=f"viewing-{name}",
                agent_id=f"profile-{name}",
                client_id=f"client-{name}",
                client_name=f"{word} visitor",
                client_email="ewa@example.com",
                property_id="home",
                proposed_datetime=NOW + timedelta(days=1),
            ),
            SignatureRequestDB(
                id=f"request-{name}",
                user_id=name,
                provider="hellosign",
                title=f"{word} lease",
                signers=[],
                status="sent",
            ),
            FavoriteDB(
                id=f"favorite-{name}",
                user_id=name,
                property_id=f"home-{name}",
                collection_id=f"folder-{name}",
                notes=word,
            ),
            Deal(
                id=f"deal-{name}",
                lead_id=f"lead-{name}",
                agent_id=name,
                property_id="home",
                deal_type="sale",
                deal_value=500_000 if word == OUR_WORD else 7_000_000,
                status="closed",
                property_city=f"{word}grad",
                notes=word,
                offer_submitted_at=NOW - timedelta(days=9),
                closed_at=NOW,
            ),
        ]
    )
    await session.flush()
    session.add_all(
        [
            ShortlistItem(
                id=f"item-{name}",
                user_id=name,
                shortlist_id=f"list-{name}",
                property_id=f"flat-{name}",
            ),
            Commission(
                deal_id=f"deal-{name}",
                agent_id=name,
                commission_rate=2,
                commission_amount=10_000,
                notes=word,
            ),
        ]
    )
    await session.flush()


async def _agency(site: WholeSite, people: dict[str, str], word: str) -> None:
    await site.settle(**dict.fromkeys(people, "agent"))
    async with site.sessions() as session:
        session.add(Agency(id=f"agency-{word}", name=f"{word} homes"))
        await session.flush()
        session.add_all(
            AgencyMember(id=f"member-{name}", agency_id=f"agency-{word}", user_id=name, role=role)
            for name, role in people.items()
        )
        await session.flush()
        for name in people:
            await _belongings(session, name, word)
            session.add(
                AgencyInvitation(
                    id=f"link-of-{name}",
                    agency_id=f"agency-{word}",
                    invited_by=f"member-{next(iter(people))}",
                    role="agent",
                    token_hash=hash_fingerprint(f"link-of-{name}", length=64),
                    expires_at=NOW + timedelta(days=1),
                )
            )
        await session.commit()


class _Provider:
    """A signature service that signs nothing."""

    def get_provider_name(self) -> str:
        return "hellosign"


@pytest.fixture
async def site(tmp_path, monkeypatch):
    async def everybody(*_: Any) -> bool:
        return True

    plus = ModuleType("plus")
    vars(plus).update(may_open_agency=everybody)
    monkeypatch.setattr(extensions, "load", lambda: (extensions.Extension("plus", plus, ()),))
    monkeypatch.setattr(app.state, "vector_store", None, raising=False)
    async with whole_site(tmp_path, monkeypatch) as site:
        for need, given in (
            (esignatures.get_esignature_service, _Provider()),
            (get_rag_qa_llm_details, (None, None, None)),
        ):
            monkeypatch.setitem(app.dependency_overrides, need, lambda given=given: given)
        async with site.sessions() as session:
            session.add_all(
                [
                    RankingConfig(id="none", name="none"),
                    MarketAnomaly(
                        id="warning",
                        anomaly_type="price_spike",
                        severity="high",
                        scope_type="city",
                        scope_id="Gdynia",
                        algorithm="z",
                        threshold_used=1,
                        metric_name="price",
                        expected_value=1,
                        actual_value=2,
                        deviation_percent=100,
                    ),
                ]
            )
            await session.commit()
        await _agency(site, OURS, OUR_WORD)
        yield site


def _filled(value: Any, names: dict[str, str]) -> Any:
    if isinstance(value, str):
        return value.format(**names)
    if isinstance(value, list):
        return [_filled(item, names) for item in value]
    if isinstance(value, dict):
        return {key: _filled(item, names) for key, item in value.items()}
    return value


def _unpacked(body: bytes) -> bytes:
    """What stands in an answer: an archive, a sheet and a report are packed."""
    if body[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            names = [name for name in archive.namelist() if not name.startswith("docProps")]
            return b"\n".join(name.encode() + _unpacked(archive.read(name)) for name in names)
    if body[:4] == b"%PDF":
        pages = PdfReader(io.BytesIO(body)).pages
        return "\n".join(page.extract_text() for page in pages).encode()
    return body


# The moment of the answer, and the number of the request.
_OF_THE_MOMENT = re.compile(r'\d{4}-\d\d-\d\dT[\d:.]+|\d{8}_\d{6}|"request_id":"\w+"')


def _said(response: Any) -> str:
    name = response.headers.get("content-disposition", "")
    return f"{_unpacked(response.content).decode('utf-8', 'ignore')} {name}"


async def _rows_of_theirs(site: WholeSite) -> list[str]:
    """Everything stored about the other agency, except the record of who asked for it."""
    rows = []
    async with site.sessions() as session:
        for table in Base.metadata.sorted_tables:
            if table.name == "audit_log_entries":
                continue
            told = [column for column in table.columns if not isinstance(column.type, LargeBinary)]
            for row in (await session.execute(select(*told))).mappings():
                if OF_THEIRS.search(str(dict(row))):
                    rows.append(f"{table.name} {dict(row)}")
    return sorted(rows)


@pytest.mark.parametrize("person", OURS)
async def test_no_answer_holds_anything_of_the_other_agency(site, person):
    await _agency(site, THEIRS, THEIR_WORD)
    before = await _rows_of_theirs(site)
    assert len(before) > 100
    wrong = []

    for line, request in WALK:
        named = "{other}" in f"{line} {request}"
        for other in THEIRS if named else ["zoe"]:
            names = {"me": person, "other": other}
            method, path = _filled(line, names).split(" ", 1)
            response = await site.as_(person, method, path, **_filled(request or {}, names))
            said = _said(response)
            # An answer may repeat the question.
            asked = f"{path} {_filled(request, names)}"
            for word in re.findall(r"[\w-]+-(?:zoe|zack|zita)\b", asked):
                said = said.replace(word, "")
            answered = response.status_code < 400
            if (
                answered
                if named
                else (not answered and person == "anna" and line not in NOT_FOR_AN_OWNER)
            ):
                wrong.append((line, other, response.status_code, said[:300]))
            elif found := OF_THEIRS.search(said):
                wrong.append((line, other, "says", said[max(0, found.start() - 90) :][:200]))

    assert not wrong, "\n".join(map(str, wrong))
    assert await _rows_of_theirs(site) == before, "something of theirs was changed"


async def _figures(site: WholeSite) -> dict[tuple[str, str], Any]:
    """What every reading request answers, for each of ours."""
    found = {}
    for person in OURS:
        for line, _ in WALK:
            if line.startswith("GET ") and "{other}" not in line:
                method, path = line.format(me=person).split(" ", 1)
                response = await site.as_(person, method, path)
                found[person, line] = (
                    response.status_code,
                    _OF_THE_MOMENT.sub("", _said(response)),
                )
    return found


async def test_no_figure_moves_when_another_agency_comes(site):
    """A name can be left out of an average, and the average still tells."""
    await _figures(site)
    alone = await _figures(site)
    failed = [(key, answer) for key, answer in alone.items() if answer[0] not in (200, 403, 404)]
    assert not failed, "\n".join(map(str, failed))

    await _agency(site, THEIRS, THEIR_WORD)
    beside = await _figures(site)

    moved = [(key, alone[key], beside[key]) for key in alone if alone[key] != beside[key]]
    assert not moved, "\n".join(map(str, moved))


@pytest.mark.parametrize("person", OURS)
async def test_the_routes_of_an_administrator_answer_nobody_of_an_agency(site, person):
    opened = []
    there = {_short(route.path) for route in _routes()}
    for route in _listed(ADMINISTRATOR):
        method, path = route.split(" ", 1)
        if path not in there:
            continue
        response = await site.as_(person, method, re.sub(r"{\w+}", "lead-anna", path))
        if response.status_code not in (401, 403, 422):
            opened.append((route, response.status_code))

    assert not opened


# Each of the leaks by itself


async def test_an_agent_is_compared_with_their_own_agency(site):
    await _agency(site, THEIRS, THEIR_WORD)
    await site.settle(lena="agent")
    async with site.sessions() as session:
        session.add(AgentProfile(user_id="lena", is_verified=True))
        await session.commit()

    for person, agents, average in (("ben", 3, 500_000), ("zack", 3, 7_000_000), ("lena", 1, 0)):
        seen = (await site.as_(person, "GET", "/agent-analytics/me/comparison")).json()
        assert (seen["total_agents"], seen["team_avg_revenue"]) == (agents, average), person


async def test_the_visitors_an_agent_counts_are_their_own(site):
    path = f"/user-activity/summary?{PERIOD}"
    await site.settle(olga="admin", carl="user")

    counted = {
        person: (await site.as_(person, "GET", path)).json()["visitors_by_locale"]
        for person in ("ben", "carl", "olga")
    }

    assert counted == {
        "ben": [{"locale": "pl", "visitors": 1}],
        "carl": [],
        "olga": [{"locale": "pl", "visitors": 3}],
    }


async def test_who_put_a_warning_away_is_told_to_them_and_to_the_administrator(site):
    await _agency(site, THEIRS, THEIR_WORD)
    await site.settle(olga="admin")
    put_away = await site.as_("zack", "POST", "/anomalies/warning/dismiss", json={})
    assert put_away.status_code == 200, put_away.text

    for path in ("/anomalies", "/anomalies/warning"):
        told = {}
        for person in ("ben", "zack", "olga"):
            answer = (await site.as_(person, "GET", path)).json()
            [warning] = answer.get("anomalies", [answer])
            assert warning["dismissed_at"]
            told[person] = warning["dismissed_by"]
        assert told == {"ben": None, "zack": "zack", "olga": "zack"}


async def test_who_changes_agencies_leaves_the_listings_of_the_first_behind(site):
    """Ben made a list with a flat of Anna's, and works for the others now."""
    await _agency(site, THEIRS, THEIR_WORD)
    body = {"name": "Ewa", "property_ids": ["flat-anna", "flat-ben"], "client_id": "client-ben"}
    made = (await site.as_("ben", "POST", "/shortlists", json=body)).json()
    shared = await site.as_("ben", "POST", f"/shortlists/{made['id']}/share")
    link = f"/shortlists/shared/{shared.json()['share_token']}"
    of_anna = next(item["id"] for item in made["items"] if item["property"]["id"] == "flat-anna")

    async def _seen() -> list[Any]:
        """The flats of the list, wherever they are told of."""
        own = (await site.as_("ben", "GET", f"/shortlists/{made['id']}")).json()["items"]
        rows = (await site.as_("ben", "GET", "/shortlists")).json()["items"]
        card = (await site.as_("ben", "GET", "/me/clients/client-ben")).json()["shortlists"]
        photo = await site.as_("ben", "GET", f"{link}/photos/photo-anna")
        liked = await site.as_("ben", "PUT", f"{link}/items/{of_anna}", json={"liked": True})
        return [
            [item["property"]["id"] for item in own],
            next(row["property_count"] for row in rows if row["id"] == made["id"]),
            next(row["property_count"] for row in card if row["id"] == made["id"]),
            len((await site.as_("ben", "GET", link)).json()["items"]),
            photo.status_code,
            liked.status_code,
        ]

    everything = [["flat-anna", "flat-ben"], 2, 2, 2, 200, 200]
    assert await _seen() == everything
    assert (await site.as_("ben", "DELETE", "/agency/members/member-ben")).status_code == 204
    assert await _seen() == everything, "who is in no agency keeps what they sent"

    token = (await site.as_("zoe", "POST", "/agency/invitations", json={"role": "agent"})).json()
    joined = await site.as_("ben", "POST", "/agency/join", json={"token": token["token"]})
    assert joined.status_code == 200, joined.text

    assert await _seen() == [["flat-ben"], 1, 1, 1, 404, 404]
