"""An extension hears about a new account once it is stored, and never holds the visitor up."""

import asyncio
import os
from collections.abc import AsyncGenerator
from types import ModuleType, SimpleNamespace

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-integration-tests")

import extensions  # noqa: E402
from api.routers import auth_jwt  # noqa: E402
from config.settings import get_settings  # noqa: E402
from core.oauth import registry  # noqa: E402
from db.database import Base, create_engine, get_db  # noqa: E402
from db.models import User  # noqa: E402
from db.repositories import MagicLinkTokenRepository, UserRepository  # noqa: E402

Sessions = async_sessionmaker[AsyncSession]

PASSWORD = "Right-Password-123"  # pragma: allowlist secret


@pytest.fixture
async def sessions(tmp_path) -> AsyncGenerator[Sessions, None]:
    # A file and not the memory: another session is then another connection,
    # and it sees only what was committed.
    engine = create_engine(f"sqlite+aiosqlite:///{(tmp_path / 'auth.db').as_posix()}")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture(autouse=True)
def deployment(monkeypatch):
    settings = get_settings()
    for name, value in {
        "auth_registration_enabled": True,
        "auth_oauth_github_enabled": True,
        "github_client_id": "gh-client",
        "github_client_secret": "gh-secret",  # pragma: allowlist secret
        "oauth_redirect_uri": "https://homes.example.test/api/v1/auth/oauth/callback",
        "frontend_url": "https://homes.example.test",
    }.items():
        monkeypatch.setattr(settings, name, value, raising=False)
    auth_jwt._auth_rate_limits.clear()
    yield
    auth_jwt._auth_rate_limits.clear()


@pytest.fixture
async def browser(sessions: Sessions) -> AsyncGenerator[AsyncClient, None]:
    app = FastAPI()
    app.include_router(auth_jwt.router, prefix="/api/v1")

    async def one_session_per_request() -> AsyncGenerator[AsyncSession, None]:
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = one_session_per_request
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="https://test") as client:
        yield client


@pytest.fixture
def install(monkeypatch):
    """Install extensions that answer a new account with these handlers."""

    def _install(*handlers) -> None:
        found = []
        for number, handler in enumerate(handlers):
            module = ModuleType(f"plus{number}")
            if handler is not None:
                module.account_created = handler  # type: ignore[attr-defined]
            found.append(extensions.Extension(module.__name__, module, ()))
        monkeypatch.setattr(extensions, "load", lambda: tuple(found))

    return _install


async def _register(browser: AsyncClient, email: str = "Anna@Example.com") -> Response:
    return await browser.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "consent_given": True},
    )


async def _follow_link(browser: AsyncClient, sessions: Sessions, token: str) -> Response:
    async with sessions() as session:
        await MagicLinkTokenRepository(session).create(
            email="ben@example.com", token=token, expires_seconds=60
        )
        await session.commit()
    return await browser.get("/api/v1/auth/magic-link/verify", params={"token": token})


async def _all_told() -> None:
    await asyncio.wait_for(asyncio.gather(*extensions.being_told), timeout=10)


async def test_a_registration_is_told_once_after_the_commit(browser, sessions, install):
    told = []

    async def account_created(account: extensions.Account) -> None:
        async with sessions() as session:
            stored = (await session.execute(select(User))).scalar_one()
        told.append((account, stored.id))

    install(account_created)
    answer = await _register(browser)
    await _all_told()

    assert answer.status_code == 201, answer.text
    ((account, stored_id),) = told
    assert account == extensions.Account(
        id=stored_id, email="anna@example.com", role="user", language="en"
    )

    # The address is taken: nobody new, nothing to tell.
    assert (await _register(browser)).status_code == 409
    await _all_told()
    assert len(told) == 1


async def test_a_sign_in_link_tells_of_a_new_account_and_not_of_a_returning_one(
    browser, sessions, install
):
    told = []

    async def account_created(account: extensions.Account) -> None:
        told.append(account.email)

    install(account_created)
    for token in ("first", "second"):
        answer = await _follow_link(browser, sessions, token)
        await _all_told()
        assert answer.status_code == 302
        assert "access_token=" in answer.headers.get("set-cookie", "")
        assert told == ["ben@example.com"]


async def test_a_provider_sign_in_tells_of_a_new_account_and_not_of_a_returning_one(
    browser, install, monkeypatch
):
    told = []

    async def account_created(account: extensions.Account) -> None:
        told.append(account.email)

    async def verify_and_get_user(code, code_verifier):
        return SimpleNamespace(
            provider="github",
            provider_user_id="42",
            email="cara@example.com",
            email_verified=True,
            name="Cara",
        )

    install(account_created)
    monkeypatch.setattr(
        registry,
        "build",
        lambda settings, name: SimpleNamespace(verify_and_get_user=verify_and_get_user),
    )
    for _ in range(2):
        browser.cookies.set("oauth_state", "state")
        browser.cookies.set("oauth_provider", "github")
        answer = await browser.get(
            "/api/v1/auth/oauth/callback", params={"code": "code", "state": "state"}
        )
        await _all_told()
        assert answer.status_code == 302
        assert "access_token=" in answer.headers.get("set-cookie", "")
        assert told == ["cara@example.com"]


async def test_a_handler_that_raises_changes_nothing_for_the_visitor(browser, install, caplog):
    told = []

    async def broken(account: extensions.Account) -> None:
        raise RuntimeError("first line\nsecond line")

    async def works(account: extensions.Account) -> None:
        told.append(account.email)

    install(broken, None, works)
    answer = await _register(browser)
    await _all_told()

    assert answer.status_code == 201
    assert answer.cookies.get("access_token") and answer.cookies.get("refresh_token")
    assert told == ["anna@example.com"]
    (record,) = [r for r in caplog.records if r.name == "extensions"]
    assert "plus0" in record.getMessage()
    assert "\n" not in record.getMessage()


async def test_a_handler_that_hangs_is_not_waited_for(browser, install, monkeypatch, caplog):
    monkeypatch.setattr(extensions, "ACCOUNT_CREATED_TIMEOUT_SECONDS", 1.0)
    told = []

    async def hangs(account: extensions.Account) -> None:
        await asyncio.Event().wait()

    async def works(account: extensions.Account) -> None:
        told.append(account.email)

    install(hangs, works)
    answer = await _register(browser)

    assert answer.status_code == 201
    # The answer is here, and the handler is still at it.
    assert extensions.being_told

    await _all_told()
    assert told == ["anna@example.com"]
    assert [r for r in caplog.records if r.name == "extensions" and "plus0" in r.getMessage()]


async def test_an_account_that_was_rolled_back_is_not_told(sessions, install):
    told = []

    async def account_created(account: extensions.Account) -> None:
        told.append(account.email)

    install(account_created)
    async with sessions() as session:
        users = UserRepository(session)
        await users.create("gone@example.com")
        await session.rollback()
        await users.create("stays@example.com")
        await session.commit()
        extensions.tell_new_accounts(session)
        # Taken off the session: a second commit does not tell again.
        extensions.tell_new_accounts(session)
    await _all_told()

    assert told == ["stays@example.com"]


async def test_without_an_extension_nothing_is_noted(sessions, install):
    install()
    async with sessions() as session:
        await UserRepository(session).create("anna@example.com")
        await session.commit()
        extensions.tell_new_accounts(session)
        assert session.info == {}
    assert not extensions.being_told
