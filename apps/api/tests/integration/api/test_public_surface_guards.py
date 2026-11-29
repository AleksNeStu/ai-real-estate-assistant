"""The public surface may not act on another person's row.

Three guards live here, and they are the same guard seen from three sides:

- the public capture endpoints name a lead by an address or an account id,
  and an address is not an identity - whoever knows one must not reach that
  person's lead, and must not write the consent the GDPR record is made of;
- the demo account carries the admin role, so a role check is not a gate on
  a demo deployment: the one write that cannot be undone needs an
  administrator who really is one;
- the ranking configuration is the deployment's own, and the key that opens
  it is a key the web frontend lends to every visitor of the page.
"""

from typing import Any, Callable, Optional
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api.deps.auth import get_current_active_user, get_current_user_optional
from api.routers import leads, ranking_config
from db.database import get_db
from db.models import Lead, User

API_KEY = "test-guard-key"  # pragma: allowlist secret - a test fixture, not a credential


def _user(user_id="user-1", email="user@example.com", role="user"):
    user = MagicMock()
    user.id = user_id
    user.email = email
    user.role = role
    user.is_active = True
    return user


def _demo_user():
    """The synthetic account a demo deployment hands to every anonymous visitor."""
    return _user(user_id="demo-user-id", email="demo@example.com", role="admin")


def _app(
    db_session,
    router=None,
    overrides: Optional[dict[Any, Callable[..., Any]]] = None,
) -> FastAPI:
    app = FastAPI()
    if router is not None:
        app.include_router(router, prefix="/api/v1")

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    for dependency, factory in (overrides or {}).items():
        app.dependency_overrides[dependency] = factory
    return app


def _client(app: FastAPI) -> AsyncClient:
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture
async def capture_client(db_session):
    """The public capture endpoints, with nobody signed in."""
    async with _client(_app(db_session, leads.router)) as client:
        yield client


class TestTheCaptureEndpoints:
    """``POST /leads/visitor`` and ``POST /leads`` are public."""

    @pytest.mark.asyncio
    async def test_an_address_does_not_reach_the_lead_of_another_person(
        self, capture_client, db_session
    ):
        """Knowing an address must not read or write that person's lead."""
        victim = Lead(id="lead-victim", visitor_id="visitor-victim", email="victim@example.com")
        db_session.add(victim)
        await db_session.commit()

        response = await capture_client.post(
            "/api/v1/leads/visitor",
            json={
                "visitor_id": "visitor-attacker",
                "email": "victim@example.com",
                "consent_given": True,
            },
        )

        assert response.status_code == 201
        assert response.json()["id"] != "lead-victim"

        await db_session.refresh(victim)
        assert victim.consent_given is False, "the consent of another person was written"
        assert victim.email == "victim@example.com"

    @pytest.mark.asyncio
    async def test_a_capture_merges_into_the_lead_of_the_own_visitor_id(
        self, capture_client, db_session
    ):
        """The visitor's own tracking id is the caller's own lead."""
        own = Lead(id="lead-own", visitor_id="visitor-own", email="own@example.com", status="new")
        db_session.add(own)
        await db_session.commit()

        response = await capture_client.post(
            "/api/v1/leads/visitor",
            json={
                "visitor_id": "visitor-own",
                "email": "own@example.com",
                "consent_given": True,
            },
        )

        assert response.status_code == 201
        assert response.json()["id"] == "lead-own"

        await db_session.refresh(own)
        assert own.consent_given is True

    @pytest.mark.asyncio
    async def test_a_signed_in_account_may_name_its_own_address(self, db_session):
        """The address the request proved is the address it may merge on."""
        proven = _user(user_id="user-owner", email="owner@example.com")
        app = _app(
            db_session,
            leads.router,
            overrides={get_current_user_optional: lambda: proven},
        )

        existing = Lead(id="lead-owner", visitor_id="visitor-elsewhere", email="owner@example.com")
        db_session.add(existing)
        await db_session.commit()

        async with _client(app) as client:
            response = await client.post(
                "/api/v1/leads/visitor",
                json={
                    "visitor_id": "visitor-new",
                    "email": "owner@example.com",
                    "consent_given": True,
                },
            )

        assert response.status_code == 201
        assert response.json()["id"] == "lead-owner"

    @pytest.mark.asyncio
    async def test_an_account_id_the_request_did_not_prove_is_not_carried(
        self, capture_client, db_session
    ):
        """A user id on its own is an assertion, not an identity."""
        response = await capture_client.post(
            "/api/v1/leads/visitor",
            json={
                "visitor_id": "visitor-new",
                "user_id": "user-victim",
                "email": "someone@example.com",
            },
        )

        assert response.status_code == 201
        assert response.json()["user_id"] is None


class TestTheDeletionOfALead:
    """The one write that cannot be undone."""

    @pytest.mark.asyncio
    async def test_the_demo_account_is_refused(self, db_session):
        """On a demo deployment the demo account answers for every visitor."""
        lead = Lead(id="lead-to-delete", visitor_id="visitor-x")
        db_session.add(lead)
        await db_session.commit()

        app = _app(db_session, leads.router, overrides={get_current_active_user: _demo_user})
        async with _client(app) as client:
            response = await client.delete("/api/v1/leads/lead-to-delete")

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_a_signed_in_administrator_may_delete(self, db_session):
        lead = Lead(id="lead-to-delete", visitor_id="visitor-x")
        db_session.add(lead)
        await db_session.commit()

        admin = _user(user_id="admin-1", email="admin@example.com", role="admin")
        app = _app(db_session, leads.router, overrides={get_current_active_user: lambda: admin})
        async with _client(app) as client:
            response = await client.delete("/api/v1/leads/lead-to-delete")

        assert response.status_code == 200


class TestTheRankingConfiguration:
    """The ranking weights are the deployment's own, not the visitor's."""

    @pytest.mark.asyncio
    async def test_the_key_alone_does_not_rewrite_the_ranking(self, db_session, monkeypatch):
        """A deployment with an administrator closes the route to the key."""
        admin = User(
            id="admin-1",
            email="admin@example.com",
            full_name="admin",
            role="admin",
            is_active=True,
            is_verified=True,
        )
        db_session.add(admin)
        await db_session.commit()

        from config.settings import get_settings

        settings = get_settings()
        monkeypatch.setattr(settings, "demo_api_key_bypass", False)
        monkeypatch.setattr(settings, "admin_emails", [])
        monkeypatch.setattr(settings, "api_access_key", API_KEY)
        monkeypatch.setattr(settings, "api_access_keys", [])

        app = _app(db_session, ranking_config.router)

        async with _client(app) as client:
            response = await client.post(
                "/api/v1/ranking/configs",
                json={"name": "a visitor's weights"},
                headers={"X-API-Key": API_KEY},
            )

        assert response.status_code == 403
