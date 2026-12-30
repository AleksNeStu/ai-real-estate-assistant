"""The magic link, end to end: request, e-mail, follow once, never twice."""

import os
from datetime import UTC, datetime, timedelta
from typing import AsyncGenerator
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-integration-tests")

from api.routers import auth_jwt  # noqa: E402
from config.settings import get_settings  # noqa: E402
from db.database import Base, create_engine, get_db  # noqa: E402
from db.models import MagicLinkToken, User  # noqa: E402

FRONTEND = "https://realty.example.test"


class _Outbox:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    async def send_magic_link_email(
        self, to: str, link: str, minutes: int, language: str = "en"
    ) -> bool:
        self.sent.append((to, link))
        return True


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    auth_jwt._auth_rate_limits.clear()
    yield
    auth_jwt._auth_rate_limits.clear()


@pytest.fixture
def outbox(monkeypatch):
    box = _Outbox()
    monkeypatch.setattr(auth_jwt, "get_email_service", lambda: box)
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_magic_link_enabled", True, raising=False)
    monkeypatch.setattr(settings, "auth_registration_enabled", True, raising=False)
    monkeypatch.setattr(settings, "frontend_url", FRONTEND, raising=False)
    return box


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


def _client(db_session, *, email_enabled: bool = True) -> AsyncClient:
    from fastapi import FastAPI

    app = FastAPI()
    app.state.email_enabled = email_enabled
    app.include_router(auth_jwt.router, prefix="/api/v1")

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _token(link: str) -> str:
    url = urlparse(link)
    assert f"{url.scheme}://{url.netloc}{url.path}" == (f"{FRONTEND}/auth/magic-link")
    return parse_qs(url.query)["token"][0]


@pytest.mark.asyncio
async def test_the_link_signs_in_once_and_creates_a_verified_account(db_session, outbox):
    async with _client(db_session) as client:
        response = await client.post("/api/v1/auth/magic-link", json={"email": "New@Example.com"})
        assert response.status_code == 202
        assert outbox.sent and outbox.sent[0][0] == "new@example.com"
        token = _token(outbox.sent[0][1])

        stored = (await db_session.execute(select(MagicLinkToken))).scalar_one()
        assert stored.token_hash != token

        # A mail scanner opens every link of a letter before the person does.
        scanner = await client.get("/api/v1/auth/magic-link/verify", params={"token": token})
        assert scanner.status_code == 302
        assert scanner.headers["location"] == f"{FRONTEND}/auth/magic-link?token={token}"
        assert "access_token=" not in scanner.headers.get("set-cookie", "")

        first = await client.post("/api/v1/auth/magic-link/verify", json={"token": token})
        assert first.status_code == 200
        assert "access_token=" in first.headers.get("set-cookie", "")

        user = (await db_session.execute(select(User))).scalar_one()
        assert (user.email, user.is_verified) == ("new@example.com", True)

        again = await client.post("/api/v1/auth/magic-link/verify", json={"token": token})
        assert (again.status_code, again.json()["detail"]) == (400, "link_invalid")
        assert "access_token=" not in again.headers.get("set-cookie", "")


@pytest.mark.asyncio
async def test_an_expired_link_does_not_sign_in(db_session, outbox):
    async with _client(db_session) as client:
        await client.post("/api/v1/auth/magic-link", json={"email": "late@example.com"})
        token = _token(outbox.sent[0][1])
        await db_session.execute(
            update(MagicLinkToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        await db_session.commit()

        response = await client.post("/api/v1/auth/magic-link/verify", json={"token": token})
        assert (response.status_code, response.json()["detail"]) == (400, "link_invalid")


@pytest.mark.asyncio
async def test_the_answer_is_the_same_and_the_address_is_limited(db_session, outbox):
    async with _client(db_session) as client:
        answers = set()
        for _ in range(5):
            response = await client.post(
                "/api/v1/auth/magic-link", json={"email": "spam@example.com"}
            )
            assert response.status_code == 202
            answers.add(response.json()["message"])
    assert len(answers) == 1
    assert len(outbox.sent) == 3


@pytest.mark.asyncio
async def test_without_a_mail_transport_there_is_no_magic_link(db_session, outbox):
    async with _client(db_session, email_enabled=False) as client:
        response = await client.post("/api/v1/auth/magic-link", json={"email": "a@example.com"})
    assert response.status_code == 404
    assert outbox.sent == []


@pytest.mark.asyncio
async def test_a_forged_token_is_refused(db_session, outbox):
    async with _client(db_session) as client:
        response = await client.post(
            "/api/v1/auth/magic-link/verify", json={"token": "not-a-token"}
        )
    assert (response.status_code, response.json()["detail"]) == (400, "link_invalid")
