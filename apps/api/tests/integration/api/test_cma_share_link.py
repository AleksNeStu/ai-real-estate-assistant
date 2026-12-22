"""The link of a CMA report opens it for anyone, until its owner takes it back."""

from datetime import UTC, datetime, timedelta
from typing import Optional
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from langchain_core.documents import Document
from sqlalchemy import update

from api.deps.auth import get_current_active_user
from api.routers import cma
from db.database import get_db
from db.models import CMAReportDB, User

pytestmark = pytest.mark.asyncio


def _flat(id: str, price: float, **facts) -> Document:
    metadata = {
        "id": id,
        "address": f"ul. Testowa {id}",
        "city": "Kraków",
        "price": price,
        "currency": "PLN",
        "area_sqm": 60.0,
        "rooms": 3.0,
        "property_type": "apartment",
        "listing_type": "sale",
        "lat": 50.06,
        "lon": 19.94,
        "year_built": 2010,
        **facts,
    }
    return Document(page_content="A flat.", metadata=metadata)


SUBJECT = _flat("1", 600_000)
OTHERS = [_flat("2", 620_000), _flat("3", 590_000), _flat("4", 640_000, has_garden=True)]


@pytest.fixture
async def people(db_session):
    people = {name: User(id=name, email=f"{name}@example.com") for name in ("anna", "ben")}
    db_session.add_all(people.values())
    await db_session.flush()
    return people


class Browser(AsyncClient):
    """Somebody at the site: a signed-in person, or nobody."""

    person: Optional[str] = "anna"


@pytest.fixture
async def client(db_session, people, monkeypatch):
    store = MagicMock()
    store.get_properties_by_ids.return_value = [SUBJECT]
    store.search_by_metadata.return_value = [SUBJECT, *OTHERS]
    monkeypatch.setattr(cma, "get_vector_store", lambda: store)

    app = FastAPI()
    app.include_router(cma.router, prefix="/api/v1")

    browser = Browser(transport=ASGITransport(app=app), base_url="http://test/api/v1/cma")

    def signed_in():
        if browser.person is None:
            raise HTTPException(status_code=401)
        return people[browser.person]

    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_active_user] = signed_in
    async with browser:
        yield browser


@pytest.fixture
async def report(client) -> dict:
    response = await client.post("/generate", json={"subject_property_id": "1"})
    assert response.status_code == 200, response.text
    return dict(response.json())


async def _share(client, report: dict) -> str:
    response = await client.post(f"/{report['id']}/share")
    assert response.status_code == 200, response.text
    return str(response.json()["share_token"])


async def test_the_link_opens_the_report_without_an_account(client, report):
    token = await _share(client, report)
    client.person = None

    response = await client.get(f"/shared/{token}")

    assert response.status_code == 200, response.text
    shared = response.json()
    assert shared["valuation"] == report["valuation"]
    assert shared["subject_address"] == "ul. Testowa 1"
    assert shared["subject_currency"] == "PLN"
    assert "anna" not in response.text, "the link does not name the owner"
    assert token not in response.text


async def test_the_number_of_a_report_is_not_its_link(client, report):
    client.person = None

    assert (await client.get(f"/shared/{report['id']}")).status_code == 404


async def test_asking_twice_gives_the_same_link(client, report):
    assert await _share(client, report) == await _share(client, report)


async def test_a_link_that_was_taken_back_opens_nothing_and_never_returns(client, report):
    old = await _share(client, report)

    assert (await client.delete(f"/{report['id']}/share")).status_code == 204

    assert (await client.get(f"/shared/{old}")).status_code == 404
    assert await _share(client, report) != old


async def test_nobody_shares_or_unshares_a_report_of_somebody_else(client, report):
    token = await _share(client, report)
    client.person = "ben"

    assert (await client.post(f"/{report['id']}/share")).status_code == 404
    assert (await client.delete(f"/{report['id']}/share")).status_code == 404
    assert (await client.get(f"/shared/{token}")).status_code == 200


async def test_the_link_ends_with_the_report(client, report, db_session):
    token = await _share(client, report)
    past = datetime.now(UTC) - timedelta(minutes=1)
    await db_session.execute(update(CMAReportDB).values(expires_at=past))

    assert (await client.get(f"/shared/{token}")).status_code == 404


async def test_a_garden_nobody_mentioned_does_not_change_the_price(client, report):
    """The subject says nothing about a garden, so the one that has it is not worth more."""
    prices = {row["property_id"]: row for row in report["comparables"]}

    assert "has_garden" not in report["subject_amenities"]
    assert not [a for a in prices["4"]["adjustments"] if "garden" in str(a).lower()]
