"""A distribution adds routes and tables without a change to the shared files."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

API = Path(__file__).resolve().parents[2]

PACKAGE = """
from fastapi import APIRouter
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from db.database import Base, standalone_session
from extensions import Account, Job

class Invoice(Base):
    __tablename__ = "plus_invoices"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)

router = APIRouter()

@router.get("/invoices")
async def invoices() -> list[str]:
    return ["one"]

@router.get("/properties")
async def not_yours() -> str:
    return "taken over"

def register(app):
    app.include_router(router, prefix="/api/v1")

async def _store(id: str) -> None:
    async with standalone_session() as session:
        session.add(Invoice(id=id))
        await session.commit()

async def account_created(account: Account) -> None:
    await _store("for " + account.email)

async def _bill() -> None:
    await _store("from the job")

jobs = [Job(name="bill", every_seconds=3600, run=_bill)]
"""
MIGRATION = """
import sqlalchemy as sa
from alembic import op

revision = "plus_{number}"
down_revision = {parent!r}

def upgrade():
    {step}
"""


@pytest.fixture
def plus(tmp_path) -> Path:
    """A distribution with one table, one route and one migration."""
    folder: Path = tmp_path / "plus"
    (folder / "migrations").mkdir(parents=True)
    (folder / "__init__.py").write_text(PACKAGE, encoding="utf-8")
    _migration(folder, 1, None, 'op.create_table("plus_invoices", sa.Column("id", sa.String(36)))')
    return folder


def _migration(folder: Path, number: int, parent: str | None, step: str) -> None:
    text = MIGRATION.format(number=number, parent=parent, step=step)
    (folder / "migrations" / f"{number}.py").write_text(text, encoding="utf-8")


def _run(folder: Path, *arguments: str, **environment: str) -> str:
    """Run the service's own Python with the distribution installed next to it."""
    result = subprocess.run(
        [sys.executable, *arguments],
        cwd=API,
        capture_output=True,
        text=True,
        timeout=110,
        env={
            **os.environ,
            "PYTHONPATH": str(folder.parent),
            "DATABASE_URL": f"sqlite+aiosqlite:///{folder.parent / 'auth.db'}",
            "EXTENSIONS": "plus",
            **environment,
        },
    )
    assert result.returncode == 0, result.stderr[-3000:]
    return result.stdout


def _read(folder: Path, sql: str) -> list[tuple]:
    connection = sqlite3.connect(folder.parent / "auth.db")
    try:
        return connection.execute(sql).fetchall()
    finally:
        connection.close()


def test_the_tables_of_an_extension_follow_a_chain_of_their_own(plus):
    # The application was there first.
    _run(plus, "-m", "db.migrate", EXTENSIONS="")
    tables = "SELECT name FROM sqlite_master WHERE name LIKE '%plus%'"
    assert _read(plus, tables) == []
    ours = _read(plus, "SELECT version_num FROM alembic_version")

    _run(plus, "-m", "db.migrate")
    assert _read(plus, "SELECT version_num FROM alembic_version_plus") == [("plus_1",)]

    step = 'op.add_column("plus_invoices", sa.Column("total", sa.Integer()))'
    _migration(plus, 2, "plus_1", step)
    _run(plus, "-m", "db.migrate")

    assert _read(plus, "SELECT id, total FROM plus_invoices") == []
    assert _read(plus, "SELECT version_num FROM alembic_version_plus") == [("plus_2",)]
    assert _read(plus, "SELECT version_num FROM alembic_version") == ours


def test_the_version_table_of_an_extension_is_no_difference(plus):
    _run(plus, "-m", "db.migrate")

    found = _run(
        plus,
        "-c",
        "import asyncio\n"
        "from db.database import get_engine\n"
        "from db.migrate import differences\n"
        "print('FOUND', asyncio.run(differences(get_engine())))",
    )

    assert "FOUND [" in found
    assert "alembic_version" not in found


def test_the_routes_of_an_extension_are_added_and_ours_stay(plus):
    answers = _run(
        plus,
        "-c",
        "from starlette.testclient import TestClient\n"
        "from api.main import app\n"
        "browser = TestClient(app, raise_server_exceptions=False)\n"
        "print('ADDED', browser.get('/api/v1/invoices').json())\n"
        "print('OURS', browser.get('/api/v1/properties').text)",
    )

    assert "ADDED ['one']" in answers
    assert "OURS" in answers and "taken over" not in answers


def test_an_extension_hears_of_an_account_and_runs_a_job(plus):
    _run(plus, "-m", "db.migrate")

    _run(
        plus,
        "-c",
        "import asyncio\n"
        "from unittest.mock import MagicMock\n"
        "import extensions\n"
        "from db.database import standalone_session\n"
        "from db.repositories import UserRepository\n"
        "from notifications.scheduler import NotificationScheduler\n"
        "async def sign_up():\n"
        "    async with standalone_session() as session:\n"
        "        await UserRepository(session).create('anna@example.com')\n"
        "        await session.commit()\n"
        "        extensions.tell_new_accounts(session)\n"
        "    await asyncio.gather(*extensions.being_told)\n"
        "asyncio.run(sign_up())\n"
        "scheduler = NotificationScheduler(MagicMock(), can_deliver=False)\n"
        "scheduler._run_extension_jobs(__import__('datetime').datetime.now())",
    )

    stored = _read(plus, "SELECT id FROM plus_invoices ORDER BY id")
    assert stored == [("for anna@example.com",), ("from the job",)]
