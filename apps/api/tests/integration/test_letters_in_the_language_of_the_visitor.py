"""The first letters an account gets are in the language the visitor reads the site in.

They were English for everybody, and so was every new account: a Polish agent got English
letters about their own clients until they found the setting.
"""

import os
import re
from typing import Any, AsyncGenerator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-integration-tests")

from api.routers import auth_jwt  # noqa: E402
from config.settings import get_settings  # noqa: E402
from core.email import EmailMessage, EmailProvider, EmailService  # noqa: E402
from db.database import get_db  # noqa: E402
from db.models import User  # noqa: E402

PASSWORD = "Right-Password-123"  # pragma: allowlist secret
POLISH = {"Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8"}


class _Postbox(EmailProvider):
    def __init__(self) -> None:
        self.letters: list[EmailMessage] = []

    @property
    def name(self) -> str:
        return "postbox"

    async def send(self, message: EmailMessage) -> bool:
        self.letters.append(message)
        return True


@pytest.fixture
def postbox(monkeypatch: pytest.MonkeyPatch) -> _Postbox:
    box = _Postbox()
    monkeypatch.setattr(auth_jwt, "get_email_service", lambda: EmailService(box, "a@example.com"))
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_magic_link_enabled", True, raising=False)
    monkeypatch.setattr(settings, "frontend_url", "https://site.example", raising=False)
    auth_jwt._auth_rate_limits.clear()
    return box


@pytest.fixture
async def browser(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    app = FastAPI()
    app.state.email_enabled = True
    app.include_router(auth_jwt.router, prefix="/api/v1")

    async def _session() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _register(browser: AsyncClient, email: str, **request: Any) -> None:
    person = {"email": email, "password": PASSWORD, "consent_given": True}
    answer = await browser.post("/api/v1/auth/register", json=person, **request)
    assert answer.status_code == 201


async def test_a_new_account_has_the_language_of_the_visitor(
    browser: AsyncClient, postbox: _Postbox, db_session: AsyncSession
) -> None:
    await _register(browser, "browser@example.com", headers=POLISH)
    # What the visitor chose on the site counts more than what the browser says.
    await _register(browser, "chosen@example.com", headers={**POLISH, "Cookie": "NEXT_LOCALE=ru"})
    await _register(browser, "unknown@example.com", headers={"Accept-Language": "xx,*;q=0.1"})

    languages = {user.email: user.language for user in await db_session.scalars(select(User))}
    assert languages == {
        "browser@example.com": "pl",
        "chosen@example.com": "ru",
        "unknown@example.com": "en",
    }


@pytest.mark.parametrize(
    ("headers", "subject", "said"),
    [
        (POLISH, "Zmiana hasła", "Link jest ważny przez godzinę."),
        ({"Accept-Language": "ru"}, "Смена пароля", "Ссылка действует один час."),
        ({"Accept-Language": "de"}, "Reset your password", "The link works for one hour."),
    ],
)
async def test_the_letter_about_the_password(
    browser: AsyncClient, postbox: _Postbox, headers: dict[str, str], subject: str, said: str
) -> None:
    await _register(browser, "anna@example.com", headers=headers)

    await browser.post(
        "/api/v1/auth/forgot-password", json={"email": "anna@example.com"}, headers=headers
    )

    # The first letter confirms the address.
    letter = postbox.letters[-1]
    assert letter.subject == subject
    assert said in letter.body and said in (letter.html_body or "")
    assert "https://site.example/auth/reset-password?token=" in letter.body


async def test_the_link_to_sign_in(browser: AsyncClient, postbox: _Postbox) -> None:
    await browser.post(
        "/api/v1/auth/magic-link", json={"email": "anna@example.com"}, headers=POLISH
    )

    [letter] = postbox.letters
    assert letter.subject == "Link do logowania"
    assert "Link działa raz i wygasa za 15 min." in letter.body


async def test_sign_up_sends_the_link_that_confirms_the_address(
    browser: AsyncClient, postbox: _Postbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The account could do nothing that asks for a confirmed address, and nobody wrote to it."""
    monkeypatch.setattr(get_settings(), "auth_email_verification_required", True, raising=False)
    await _register(browser, "anna@example.com", headers=POLISH)

    [letter] = postbox.letters
    assert letter.to == "anna@example.com"
    assert letter.subject == "Potwierdź swój adres e-mail"
    [link] = re.findall(r"https://site\.example/auth/verify-email\?token=([\w.-]+)", letter.body)
    answer = await browser.post("/api/v1/auth/verify-email", json={"token": link})
    assert answer.status_code == 200


async def test_sign_up_works_when_the_letter_cannot_be_sent(
    browser: AsyncClient, postbox: _Postbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(message: EmailMessage) -> bool:
        raise OSError("no mail server")

    monkeypatch.setattr(postbox, "send", broken)
    monkeypatch.setattr(get_settings(), "auth_email_verification_required", True, raising=False)
    await _register(browser, "anna@example.com")
