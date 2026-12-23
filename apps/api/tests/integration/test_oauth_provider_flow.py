"""
The OAuth sign-in, end to end, through the real router and a real database.

Wave 0 of the multi-provider sign-in: one provider (GitHub) crosses every
layer - the generic start route, the provider the callback picks from the
cookie, the account linking, the session cookies and the capability the
interface reads. Only GitHub's own HTTP endpoints are stubbed, at the network
boundary (an httpx MockTransport); the router, the repositories and the
SQLite database are the real ones.
"""

import os
from typing import AsyncGenerator
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-integration-tests")

from api.routers import auth_jwt  # noqa: E402
from api.routers.capabilities import build_capabilities  # noqa: E402
from config.settings import get_settings  # noqa: E402
from core.oauth import base as oauth_base  # noqa: E402
from db.database import Base, create_engine, get_db  # noqa: E402
from db.models import OAuthAccount, User  # noqa: E402

FRONTEND = "https://realty.example.test"
CALLBACK = f"{FRONTEND}/api/v1/auth/oauth/callback"


def github_transport(*, emails: list[dict], user_id: int = 4242) -> httpx.MockTransport:
    """GitHub's token, user and e-mail endpoints, answered locally."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://github.com/login/oauth/access_token":
            body = parse_qs(request.content.decode())
            assert body["code"] == ["the-code"]
            assert body["client_id"] == ["gh-client"]
            assert "code_verifier" in body
            return httpx.Response(200, json={"access_token": "gh-token", "token_type": "bearer"})
        assert request.headers["Authorization"] == "Bearer gh-token"
        if url == "https://api.github.com/user":
            return httpx.Response(
                200, json={"id": user_id, "login": "octo", "name": "Octo Cat", "email": None}
            )
        if url == "https://api.github.com/user/emails":
            return httpx.Response(200, json=emails)
        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    auth_jwt._auth_rate_limits.clear()
    yield
    auth_jwt._auth_rate_limits.clear()


@pytest.fixture
def github_settings(monkeypatch):
    settings = get_settings()
    for name, value in {
        "auth_jwt_enabled": True,
        "auth_oauth_github_enabled": True,
        "github_client_id": "gh-client",
        "github_client_secret": "gh-secret",  # pragma: allowlist secret
        "oauth_redirect_uri": CALLBACK,
        "frontend_url": FRONTEND,
    }.items():
        monkeypatch.setattr(settings, name, value, raising=False)
    return settings


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_engine(
        "sqlite+aiosqlite:///:memory:", echo=False, connect_args={"check_same_thread": False}
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(auth_jwt.router, prefix="/api/v1")

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c:
        yield c


async def _start(client: AsyncClient) -> str:
    response = await client.get("/api/v1/auth/oauth/github")
    assert response.status_code == 200, response.text
    url = urlparse(response.json()["authorization_url"])
    assert f"{url.scheme}://{url.netloc}{url.path}" == "https://github.com/login/oauth/authorize"
    query = parse_qs(url.query)
    assert query["client_id"] == ["gh-client"]
    assert query["redirect_uri"] == [CALLBACK]
    assert query["code_challenge_method"] == ["S256"]
    assert client.cookies.get("oauth_provider") == "github"
    return str(query["state"][0])


@pytest.mark.asyncio
async def test_github_sign_in_creates_the_account_and_the_session(
    client, db_session, github_settings, monkeypatch
):
    monkeypatch.setattr(
        oauth_base,
        "HTTP_TRANSPORT",
        github_transport(
            emails=[
                {"email": "other@example.com", "primary": False, "verified": True},
                {"email": "octo@example.com", "primary": True, "verified": True},
            ]
        ),
    )

    state = await _start(client)
    response = await client.get(
        "/api/v1/auth/oauth/callback", params={"code": "the-code", "state": state}
    )

    assert response.status_code == 302, response.text
    assert response.headers["location"] == f"{FRONTEND}/auth/oauth/callback"
    assert "access_token=" in response.headers.get("set-cookie", "")

    # The browser follows the redirect at once: the account has to be there.
    await db_session.rollback()
    user = (await db_session.execute(select(User))).scalar_one()
    assert user.email == "octo@example.com"
    assert user.is_verified is True
    link = (await db_session.execute(select(OAuthAccount))).scalar_one()
    assert (link.provider, link.provider_user_id, link.user_id) == ("github", "4242", user.id)


@pytest.mark.asyncio
async def test_an_unverified_email_never_links_to_an_existing_account(
    client, db_session, github_settings, monkeypatch
):
    from db.user_repos import UserRepository

    owner = await UserRepository(db_session).create(
        email="victim@example.com", full_name="Owner", is_verified=True
    )
    await db_session.commit()

    monkeypatch.setattr(
        oauth_base,
        "HTTP_TRANSPORT",
        github_transport(
            emails=[{"email": "victim@example.com", "primary": True, "verified": False}]
        ),
    )

    state = await _start(client)
    response = await client.get(
        "/api/v1/auth/oauth/callback", params={"code": "the-code", "state": state}
    )

    assert response.status_code == 302
    location = urlparse(response.headers["location"])
    assert location.path == "/auth/oauth/callback"
    assert parse_qs(location.query)["error"] == ["account_exists"]
    assert "access_token=" not in response.headers.get("set-cookie", "")
    links = (await db_session.execute(select(OAuthAccount))).scalars().all()
    assert links == []
    assert (await db_session.get(User, owner.id)).email == "victim@example.com"


@pytest.mark.asyncio
async def test_a_mismatched_state_ends_on_the_interface_not_on_json(client, github_settings):
    await _start(client)
    response = await client.get(
        "/api/v1/auth/oauth/callback", params={"code": "the-code", "state": "forged"}
    )
    assert response.status_code == 302
    assert parse_qs(urlparse(response.headers["location"]).query)["error"] == ["invalid_state"]


@pytest.mark.asyncio
async def test_the_capability_reports_github(github_settings):
    capabilities = build_capabilities(email_enabled=False)
    assert capabilities["auth"]["oauth"]["github"] is True


@pytest.mark.asyncio
async def test_an_unknown_provider_is_a_404(client, github_settings):
    response = await client.get("/api/v1/auth/oauth/myspace")
    assert response.status_code == 404
