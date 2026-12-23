"""An account sees where it is signed in and ends it, over a real cookie jar."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api.deps.auth import get_current_active_user
from api.routers import auth_jwt
from api.routers.leads.privacy import DEMO_USER_ID
from db.database import get_db
from db.models import User

PASSWORD = "Long-enough-1!"  # pragma: allowlist secret
pytestmark = pytest.mark.asyncio


@pytest.fixture
def app(db_session):
    app = FastAPI()
    app.include_router(auth_jwt.router, prefix="/api/v1")

    async def database():
        yield db_session

    app.dependency_overrides[get_db] = database
    auth_jwt._auth_rate_limits.clear()
    return app


@pytest.fixture
def browser(app):
    """A new browser each time: its own cookies and its own name."""

    def open_(name: str) -> AsyncClient:
        return AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers={"User-Agent": name},
        )

    return open_


async def _sign_in(browser: AsyncClient, email: str = "anna@example.com") -> AsyncClient:
    body = {"email": email, "password": PASSWORD}
    if (await browser.post("/api/v1/auth/login", json=body)).status_code != 200:
        answer = await browser.post("/api/v1/auth/register", json={**body, "consent_given": True})
        assert answer.status_code == 201, answer.text
    return browser


async def _sessions(browser: AsyncClient) -> list[dict]:
    answer = await browser.get("/api/v1/auth/sessions")
    assert answer.status_code == 200, answer.text
    sessions: list[dict] = answer.json()["sessions"]
    return sessions


def _cookie(answer, name: str) -> str:
    lines: list[str] = answer.headers.get_list("set-cookie")
    return next(line for line in lines if line.startswith(f"{name}=") and "Max-Age=0" not in line)


def _life(answer, name: str) -> int:
    return int(_cookie(answer, name).lower().partition("max-age=")[2].partition(";")[0])


async def test_the_browser_knows_of_its_session_as_long_as_there_is_one(browser):
    """The mark went with the token of fifteen minutes, and so did the session: a page
    that sees no mark asks for nothing and shows a visitor."""
    phone = browser("Phone")
    body = {"email": "anna@example.com", "password": PASSWORD, "consent_given": True}

    answer = await phone.post("/api/v1/auth/register", json=body)

    assert _life(answer, "access_token") == 15 * 60
    assert _life(answer, "csrf_token") == _life(answer, "refresh_token") == 7 * 24 * 60 * 60


async def test_a_renewed_session_keeps_its_mark(browser):
    """A request that left before the renewal carries the mark of before."""
    phone = await _sign_in(browser("Phone"))
    mark = phone.cookies["csrf_token"]

    answer = await phone.post("/api/v1/auth/refresh")

    assert answer.status_code == 200
    assert _cookie(answer, "csrf_token").startswith(f"csrf_token={mark};")
    assert (await phone.get("/api/v1/auth/me")).status_code == 200


async def test_a_mark_that_is_not_ours_is_not_repeated(browser):
    phone = await _sign_in(browser("Phone"))
    phone.cookies.delete("csrf_token")
    phone.cookies.set("csrf_token", "somebody-elses")

    answer = await phone.post("/api/v1/auth/refresh")

    mark = _cookie(answer, "csrf_token").partition("=")[2].partition(";")[0]
    assert answer.status_code == 200
    assert len(mark) == 43


async def test_the_list_names_each_browser_and_marks_this_one(browser):
    await _sign_in(browser("Phone"))
    laptop = await _sign_in(browser("Laptop"))

    found = {row["user_agent"]: row["current"] for row in await _sessions(laptop)}

    assert found == {"Phone": False, "Laptop": True}
    # With its zone, or a browser takes the time for its own.
    assert all(row["last_active_at"].endswith("Z") for row in await _sessions(laptop))


async def test_an_ended_session_cannot_be_continued(browser):
    phone = await _sign_in(browser("Phone"))
    laptop = await _sign_in(browser("Laptop"))
    phone_id = next(r["id"] for r in await _sessions(laptop) if r["user_agent"] == "Phone")

    assert (await laptop.delete(f"/api/v1/auth/sessions/{phone_id}")).status_code == 204

    assert (await phone.post("/api/v1/auth/refresh")).status_code == 401
    assert (await laptop.post("/api/v1/auth/refresh")).status_code == 200


async def test_ending_the_others_keeps_this_one(browser):
    phone = await _sign_in(browser("Phone"))
    tablet = await _sign_in(browser("Tablet"))
    laptop = await _sign_in(browser("Laptop"))

    assert (await laptop.delete("/api/v1/auth/sessions")).status_code == 204

    assert [row["user_agent"] for row in await _sessions(laptop)] == ["Laptop"]
    for ended in (phone, tablet):
        assert (await ended.post("/api/v1/auth/refresh")).status_code == 401


async def test_nobody_ends_the_session_of_another_account(browser):
    anna = await _sign_in(browser("Phone"))
    bob = await _sign_in(browser("Laptop"), "bob@example.com")
    annas = (await _sessions(anna))[0]["id"]

    assert (await bob.delete(f"/api/v1/auth/sessions/{annas}")).status_code == 404
    assert (await bob.delete("/api/v1/auth/sessions")).status_code == 204

    assert (await anna.post("/api/v1/auth/refresh")).status_code == 200


async def test_signing_out_ends_the_session_on_the_server(browser):
    """The browser did not send the cookie to this route, so nothing was ended."""
    phone = await _sign_in(browser("Phone"))
    token = phone.cookies["refresh_token"]

    assert (await phone.post("/api/v1/auth/logout")).status_code == 200

    stolen = browser("Elsewhere")
    stolen.cookies.set("refresh_token", token)
    assert (await stolen.post("/api/v1/auth/refresh")).status_code == 401


async def test_the_shared_demo_account_shows_no_sessions(app, browser):
    app.dependency_overrides[get_current_active_user] = lambda: User(
        id=DEMO_USER_ID, email="demo@example.com"
    )

    assert (await browser("Anyone").get("/api/v1/auth/sessions")).status_code == 403
    assert (await browser("Anyone").delete("/api/v1/auth/sessions")).status_code == 403
