"""A person takes their data with them, or takes it away for good."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from api.deps.auth import get_current_active_user
from api.routers import profile
from db.agency_repos import AgencyRepository
from db.database import Base, get_db
from db.models import (
    Agency,
    AgencyMember,
    AgentInquiry,
    AgentProfile,
    AgentProperty,
    AuditLogEntry,
    CMAReportDB,
    DocumentDB,
    FavoriteDB,
    Lead,
    MagicLinkToken,
    RefreshToken,
    SavedSearchDB,
    Shortlist,
    ShortlistItem,
    User,
)
from db.repositories import AuditLogRepository
from services.account_data import _tables_of_an_account

pytestmark = pytest.mark.asyncio
SOON = datetime(2030, 1, 1, tzinfo=UTC)


async def _account(session, name: str, folder: Path) -> User:
    """A person who used everything."""
    address = f"{name}@example.com"
    user = User(id=name, email=address, hashed_password="pbkdf2-of-" + name, full_name=name)
    session.add(user)
    await session.flush()
    file = folder / f"{name}.pdf"
    file.write_text("a contract")
    session.add_all(
        [
            FavoriteDB(user_id=name, property_id="flat-1", notes=f"{name} likes it"),
            SavedSearchDB(user_id=name, name=f"{name} search", filters={"city": "Kraków"}),
            RefreshToken(user_id=name, token_hash="refresh-of-" + name, expires_at=SOON),
            CMAReportDB(
                user_id=name,
                status="completed",
                subject_property_id="flat-1",
                share_token="link-of-" + name,
            ),
            DocumentDB(
                user_id=name,
                filename=file.name,
                original_filename="contract.pdf",
                file_type="application/pdf",
                file_size=1,
                storage_path=str(file),
            ),
            Lead(visitor_id="signed-in-" + name, user_id=name),
            Lead(visitor_id="before-" + name, email=address.upper()),
            MagicLinkToken(email=address, token_hash="magic-of-" + name, expires_at=SOON),
        ]
    )
    await session.flush()
    flat = AgentProperty(user_id=name, city="Kraków", title=f"{name} sells it", details={})
    shortlist = Shortlist(user_id=name, name=f"{name} client", share_token="shared-by-" + name)
    session.add_all([flat, shortlist])
    await session.flush()
    session.add(ShortlistItem(user_id=name, shortlist_id=shortlist.id, property_id=flat.id))
    await session.flush()
    await AuditLogRepository(session).append(
        action="login", actor_id=name, actor_email=address, ip_address="203.0.113.7"
    )
    return user


@pytest.fixture
async def anna(db_session, tmp_path):
    return await _account(db_session, "anna", tmp_path)


@pytest.fixture
async def ben(db_session, tmp_path):
    return await _account(db_session, "ben", tmp_path)


@pytest.fixture
async def client(db_session, anna):
    app = FastAPI()
    app.include_router(profile.router)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_active_user] = lambda: anna
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _delete(client, email: str = "Anna@example.com"):
    return await client.request("DELETE", "/profile", json={"email": email})


async def test_the_export_holds_everything_of_one_person(client, ben):
    response = await client.get("/profile/export")

    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    data = response.json()
    assert data["account"]["email"] == "anna@example.com"
    assert data["favorites"][0]["notes"] == "anna likes it"
    assert data["saved_searches"][0]["filters"] == {"city": "Kraków"}
    assert {"documents", "cma_reports", "leads"} <= data.keys()
    assert data["agent_properties"][0]["title"] == "anna sells it"
    assert data["shortlists"][0]["name"] == "anna client"
    assert len(data["shortlist_items"]) == 1
    assert "ben" not in response.text


async def test_the_export_holds_no_keys(client):
    text = (await client.get("/profile/export")).text

    for secret in ("pbkdf2-of-", "refresh-of-", "link-of-", "shared-by-"):
        assert secret not in text


async def test_deleting_an_account_leaves_no_row_and_no_file(client, db_session, tmp_path, ben):
    response = await _delete(client)

    assert response.status_code == 204, response.text
    for table, owners in _tables_of_an_account():
        for owner in owners:
            left = await db_session.scalar(
                select(func.count()).select_from(table).where(owner == "anna")
            )
            assert left == 0, table.name
    for model in (Lead, MagicLinkToken):
        addresses = (await db_session.execute(select(model.email))).scalars()
        assert not [a for a in addresses if a and a.lower() == "anna@example.com"]
    assert not (tmp_path / "anna.pdf").exists()


async def test_nobody_else_loses_anything(client, db_session, tmp_path, ben):
    before = {
        table.name: await db_session.scalar(select(func.count()).select_from(table))
        for table in Base.metadata.sorted_tables
    }

    await _delete(client)

    for name in (
        "users",
        "favorites",
        "saved_searches",
        "documents",
        "leads",
        "cma_reports",
        "shortlists",
    ):
        left = await db_session.scalar(select(func.count()).select_from(Base.metadata.tables[name]))
        assert left == before[name] / 2, name
    assert (tmp_path / "ben.pdf").exists()


async def test_the_record_of_actions_stays_whole_and_leads_to_nobody(client, db_session, ben):
    await _delete(client)

    db_session.expunge_all()
    entries = {e.actor_id: e for e in (await db_session.execute(select(AuditLogEntry))).scalars()}
    assert (entries["anna"].actor_email, entries["anna"].ip_address) == (None, None)
    assert entries["ben"].actor_email == "ben@example.com"
    verdict = await AuditLogRepository(db_session).verify_chain()
    assert verdict["valid"] and verdict["integrity_valid"], verdict


async def test_a_message_to_an_agent_stays_with_the_agent(client, db_session, ben):
    db_session.add(AgentProfile(id="agent", user_id="ben"))
    await db_session.flush()
    db_session.add(
        AgentInquiry(
            agent_id="agent",
            user_id="anna",
            name="Anna",
            email="anna@example.com",
            inquiry_type="general",
            message="Hello",
        )
    )
    await db_session.flush()

    await _delete(client)

    assert (await db_session.execute(select(AgentInquiry.message))).scalars().all() == ["Hello"]


@pytest.mark.parametrize("another_owner", [False, True])
async def test_an_agency_does_not_outlive_its_last_owner(client, db_session, ben, another_owner):
    """Nobody is kept by an agency, and nobody is left in one that has no owner."""
    agencies = AgencyRepository(db_session)
    agency = (await agencies.open("Dom i Klucz", "anna")).agency_id
    await agencies.add(agency, "ben", "owner" if another_owner else "agent")
    exported = (await client.get("/profile/export")).json()
    assert exported["agency_members"][0]["role"] == "owner"

    assert (await _delete(client)).status_code == 204

    db_session.expunge_all()
    left = (await db_session.execute(select(AgencyMember.user_id))).scalars().all()
    assert left == (["ben"] if another_owner else [])
    assert await db_session.scalar(select(func.count(Agency.id))) == int(another_owner)
    assert await db_session.scalar(select(func.count(AgentProperty.id))) == 1


async def test_the_address_has_to_be_typed(client, db_session):
    assert (await _delete(client, "someone@example.com")).status_code == 400
    assert await db_session.get(User, "anna")


async def test_the_demo_account_stays(client, anna):
    anna.id, anna.email = "demo-user-id", "demo@example.com"

    assert (await _delete(client, "demo@example.com")).status_code == 403
