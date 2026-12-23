"""An upgrade brings the database along, whatever release created it.

The application used to call `create_all` and nothing else: a new table
appeared, a new column never did, and the migrations could not run at all,
because the project's own `alembic` folder hid the library of that name.
"""

import asyncio
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from db import database, migrate
from db.models import User

API = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.asyncio


@pytest.fixture
async def deployment(tmp_path, monkeypatch):
    """A deployment with its own database file, started as the application does."""
    path = tmp_path / "auth.db"
    monkeypatch.setattr(database, "get_database_url", lambda: f"sqlite+aiosqlite:///{path}")
    monkeypatch.setattr(database, "_engine", None)
    monkeypatch.setattr(database, "_session_factory", None)
    yield path
    await database.close_db()


def _query(path: Path, sql: str) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        rows = connection.execute(sql).fetchall()
        connection.commit()
        return rows
    finally:
        connection.close()


def _columns(path: Path, table: str) -> dict[str, bool]:
    """Column name -> whether it must have a value."""
    return {row[1]: bool(row[3]) for row in _query(path, f"PRAGMA table_info({table})")}


def _insert(path: Path, table: str, **values: str) -> None:
    """A row as an earlier release wrote it. What it has to say beside these is a zero."""
    row = {name: 0 for name, needed in _columns(path, table).items() if needed} | values
    marks = ", ".join(repr(value) for value in row.values())
    _query(path, f"INSERT INTO {table} ({', '.join(row)}) VALUES ({marks})")


def _version(path: Path) -> str:
    return str(_query(path, "SELECT version_num FROM alembic_version")[0][0])


async def _previous_release(path: Path) -> None:
    """A database `create_all` made: no version, and a column is still missing."""
    await database.init_db()
    async with database.get_session_factory()() as session:
        session.add(User(id="u1", email="a@example.com"))
        await session.commit()
    await database.close_db()
    _query(path, "DROP TABLE alembic_version")
    _query(path, "ALTER TABLE leads DROP COLUMN consent_at")
    _query(path, "ALTER TABLE users DROP COLUMN failed_login_attempts")


async def test_a_new_deployment_starts_at_the_latest_version(deployment):
    await database.init_db()

    assert _version(deployment) == migrate.head()
    assert "consent_at" in _columns(deployment, "leads")


async def test_a_database_of_an_earlier_release_gains_the_column_and_keeps_its_rows(deployment):
    await _previous_release(deployment)

    await database.init_db()

    assert "consent_at" in _columns(deployment, "leads")
    assert _query(deployment, "SELECT email FROM users") == [("a@example.com",)]
    assert _version(deployment) == migrate.head()


async def test_a_new_column_gives_the_old_rows_its_default(deployment):
    await _previous_release(deployment)

    await database.init_db()

    assert _query(deployment, "SELECT failed_login_attempts FROM users") == [(0,)]


async def test_the_database_is_copied_before_it_is_changed(deployment):
    await _previous_release(deployment)

    await database.init_db()

    copy = deployment.with_name("auth.db.before-upgrade")
    assert "consent_at" not in _columns(copy, "leads")
    assert _query(copy, "SELECT email FROM users") == [("a@example.com",)]


async def test_a_restart_changes_nothing_and_makes_no_copy(deployment):
    await database.init_db()
    before = _query(deployment, "SELECT name, sql FROM sqlite_master ORDER BY name")

    await database.init_db()

    assert _query(deployment, "SELECT name, sql FROM sqlite_master ORDER BY name") == before
    assert not deployment.with_name("auth.db.before-upgrade").exists()


async def test_processes_that_start_together_upgrade_once(deployment):
    """Two workers on one file both saw it empty, and the second one died."""
    url = str(database.get_database_url())
    engines = [create_async_engine(url) for _ in range(3)]

    await asyncio.gather(*(migrate.upgrade_schema(engine, url) for engine in engines))

    assert _version(deployment) == migrate.head()
    for engine in engines:
        await engine.dispose()


async def test_a_database_behind_the_latest_version_is_moved_forward(deployment):
    await migrate.run("upgrade", "103eadae4a99", str(database.get_database_url()))
    assert "buyer_memory_facts" not in {
        row[0] for row in _query(deployment, "SELECT name FROM sqlite_master")
    }

    await database.init_db()

    assert _version(deployment) == migrate.head()
    assert _columns(deployment, "deals")["agent_id"] is False


async def test_listings_that_were_here_before_are_found_without_accents(deployment):
    url = str(database.get_database_url())
    await migrate.run("upgrade", "b6d2f9a4c1e8", url)
    _query(
        deployment,
        "INSERT INTO agent_properties (id, user_id, title, city, property_type, listing_type,"
        " details, created_at, updated_at) VALUES ('p1', 'u1', 'Zwykłe', 'Łódź', 'apartment',"
        " 'sale', '{}', '2026-12-23', '2026-12-23')",
    )

    await migrate.run("upgrade", "head", url)

    [(words,)] = _query(deployment, "SELECT search_text FROM agent_properties")
    assert words.split() == ["zwykle", "lodz"]


async def test_whoever_waited_before_the_upgrade_has_a_card_after_it(deployment):
    url = str(database.get_database_url())
    await migrate.run("upgrade", "d4a8e2f6b9c3", url)
    now, later = "2026-12-20 10:00:00.000000", "2099-01-01 10:00:00.000000"
    _insert(deployment, "users", id="u1", email="a@example.com", role="user")
    _insert(deployment, "agent_profiles", id="p1", user_id="u1")
    for name, email, state in (
        ("Żaneta", "Z@example.com", "new"),
        ("Żaneta", "z@example.com", "closed"),
        ("Jan", "jan@example.com", "responded"),
    ):
        sent = {"id": state, "agent_id": "p1", "name": name, "email": email, "phone": "600 100"}
        _insert(deployment, "agent_inquiries", **sent, status=state, created_at=now)
    for name, moment in (("Ola", later), ("Ewa", now)):
        seen = {"id": name, "agent_id": "p1", "client_name": name, "client_email": f"{name}@x.eu"}
        days = {"proposed_datetime": moment, "confirmed_datetime": moment}
        _insert(deployment, "viewing_appointments", **seen, **days, status="confirmed")

    await migrate.run("upgrade", "head", url)

    cards = "SELECT name, status, next_on IS NOT NULL, search_text FROM clients ORDER BY name"
    assert _query(deployment, cards) == [
        ("Ola", "open", 1, "ola\nola@x.eu\n"),
        ("Żaneta", "open", 1, "zaneta\nz@example.com\n600100"),
    ]
    linked = "SELECT id FROM agent_inquiries WHERE client_id IS NOT NULL ORDER BY id"
    assert _query(deployment, linked) == [("closed",), ("new",)]
    assert _query(deployment, "SELECT role FROM users") == [("agent",)]

    await migrate.run("downgrade", "d4a8e2f6b9c3", url)
    assert _query(deployment, "SELECT count(*) FROM agent_inquiries") == [(3,)]


async def test_a_shortlist_keeps_its_lines_when_it_learns_its_client(deployment):
    """SQLite builds the table anew. Where it enforced the keys, the lines would go."""
    url = str(database.get_database_url())
    await migrate.run("upgrade", "e7b3c9d1a5f4", url)
    _insert(deployment, "users", id="u1", email="a@example.com")
    _insert(deployment, "agent_properties", id="p1", user_id="u1", city="Kraków", details="{}")
    _insert(deployment, "shortlists", id="s1", user_id="u1", name="Ewa")
    line = {"id": "i1", "user_id": "u1", "shortlist_id": "s1", "property_id": "p1"}
    _insert(deployment, "shortlist_items", **line)

    await migrate.run("upgrade", "head", url)

    assert _query(deployment, "SELECT id FROM shortlist_items") == [("i1",)]
    keys = {row[3]: (row[2], row[6]) for row in _query(deployment, _KEYS)}
    assert keys["client_id"] == ("clients", "CASCADE")

    await migrate.run("downgrade", "e7b3c9d1a5f4", url)
    assert _query(deployment, "SELECT id FROM shortlist_items") == [("i1",)]


_KEYS = "PRAGMA foreign_key_list(shortlists)"


async def test_a_deployment_that_upgrades_elsewhere_does_not_start_on_an_old_schema(
    deployment, monkeypatch
):
    await _previous_release(deployment)
    before = _columns(deployment, "saved_searches")
    monkeypatch.setenv("MIGRATE_ON_START", "false")

    with pytest.raises(migrate.SchemaIsBehind, match=migrate.head()):
        await database.init_db()

    assert _columns(deployment, "saved_searches") == before
    monkeypatch.delenv("MIGRATE_ON_START")
    await database.init_db()
    monkeypatch.setenv("MIGRATE_ON_START", "false")
    await database.init_db()


async def test_the_migrations_build_the_schema_the_models_describe(deployment):
    """A model changed without a migration fails here, before it reaches a deployment."""
    await migrate.run("upgrade", "head", str(database.get_database_url()))

    assert await migrate.differences(database.get_engine()) == []


async def test_the_documented_command_runs():
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "heads"], cwd=API, capture_output=True, text=True
    )

    assert result.returncode == 0, result.stderr
    assert migrate.head() in result.stdout
