"""A form that sends a letter can ask for a solved challenge, and says nothing about it without a key."""

import httpx
import pytest

from api.routers import auth_jwt
from api.routers.auth_jwt import challenge
from config.settings import get_settings

from .test_magic_link_flow import (  # noqa: F401
    _clear_rate_limits,
    _client,
    db_session,
    outbox,
)

LETTERS = {
    "magic-link": {"email": "a@example.com"},
    "forgot-password": {"email": "a@example.com"},
    "resend-verification": {"email": "a@example.com"},
    "register": {
        "email": "a@example.com",
        "password": "Correct-Horse-9",  # pragma: allowlist secret - a test fixture
        "consent_given": True,
    },
}


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setattr(get_settings(), "turnstile_site_key", "site")
    monkeypatch.setattr(get_settings(), "turnstile_secret_key", "secret")


@pytest.mark.asyncio
@pytest.mark.parametrize("route", LETTERS)
async def test_no_letter_and_no_account_without_a_solved_challenge(
    route,
    keys,
    db_session,  # noqa: F811
    outbox,  # noqa: F811
    monkeypatch,
):
    async def refused(_secret, _token, _address):
        return False

    monkeypatch.setattr(challenge, "_solved", refused)
    async with _client(db_session) as client:
        for headers in ({}, {challenge.HEADER: "made up"}):
            answer = await client.post(
                f"/api/v1/auth/{route}", json=LETTERS[route], headers=headers
            )
            assert answer.status_code == 400
            assert "security check" in answer.json()["detail"]
            auth_jwt._auth_rate_limits.clear()
    assert outbox.sent == []


@pytest.mark.asyncio
async def test_a_solved_challenge_lets_the_letter_out(
    keys,
    db_session,  # noqa: F811
    outbox,  # noqa: F811
    monkeypatch,
):
    async def solved(secret, token, _address):
        return (secret, token) == ("secret", "good")

    monkeypatch.setattr(challenge, "_solved", solved)
    async with _client(db_session) as client:
        answer = await client.post(
            "/api/v1/auth/magic-link",
            json=LETTERS["magic-link"],
            headers={challenge.HEADER: "good"},
        )
    assert answer.status_code == 202
    assert len(outbox.sent) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("answer", "allowed"),
    [
        (httpx.Response(200, json={"success": True}), True),
        (httpx.Response(200, json={"success": False}), False),
        # An outage of the provider is not a failed challenge.
        (httpx.Response(503), True),
        (httpx.ConnectTimeout("silent"), True),
    ],
)
async def test_only_a_no_of_the_provider_keeps_people_out(answer, allowed, monkeypatch):
    async def post(_client, url, **_):
        if isinstance(answer, Exception):
            raise answer
        answer.request = httpx.Request("POST", url)
        return answer

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    assert await challenge._solved("secret", "token", "203.0.113.7") is allowed


def test_one_key_alone_asks_for_nothing(monkeypatch):
    monkeypatch.setattr(get_settings(), "turnstile_site_key", "site")
    monkeypatch.setattr(get_settings(), "turnstile_secret_key", "")
    assert challenge.challenge_site_key(get_settings()) is None
