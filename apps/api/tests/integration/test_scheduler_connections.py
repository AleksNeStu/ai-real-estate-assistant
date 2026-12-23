"""The jobs of the scheduler run beside the web server, not through it.

A pooled connection of asyncpg belongs to the loop that opened it. The scheduler
has a loop of its own, so on Postgres a job that borrowed a connection of the web
server failed every hour - the deletion of expired facts about buyers among them.
SQLite does not mind, so the test asks where the connection came from.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from sqlalchemy import func, select

from data.schemas import Property, PropertyCollection
from db import database
from db.models import Base, BuyerMemoryFact, PriceSnapshot, User
from notifications.scheduler import NotificationScheduler
from services import price_snapshot_service


@pytest.fixture
async def deployment(tmp_path, monkeypatch):
    url = f"sqlite+aiosqlite:///{(tmp_path / 'app.db').as_posix()}"
    monkeypatch.setattr(database, "get_database_url", lambda: url)

    def of_the_web_server():
        raise AssertionError("a connection of the web server was taken")

    monkeypatch.setattr(database, "get_session_factory", of_the_web_server)
    async with database.standalone_session() as session:
        connection = await session.connection()
        await connection.run_sync(Base.metadata.create_all)
        session.add(User(id="anna", email="anna@example.com"))
        await session.flush()
        gone = datetime.now(UTC) - timedelta(days=1)
        session.add(
            BuyerMemoryFact(user_id="anna", kind="note", content="green door", expires_at=gone)
        )
        await session.commit()
    flat = Property(id="flat-1", city="Kraków", price=500_000, area_sqm=50)
    catalogue = PropertyCollection(properties=[flat], total_count=1)
    monkeypatch.setattr(price_snapshot_service, "load_collection", lambda: catalogue)


async def _count(model) -> int:
    async with database.standalone_session() as session:
        return await session.scalar(select(func.count()).select_from(model)) or 0


@pytest.mark.parametrize(
    "job, model, left",
    [
        ("_purge_buyer_memory_async", BuyerMemoryFact, 0),
        ("_capture_price_snapshots_async", PriceSnapshot, 1),
        ("_run_anomaly_detection_async", None, None),
    ],
)
async def test_a_job_opens_a_connection_of_its_own(deployment, tmp_path, job, model, left):
    scheduler = NotificationScheduler(
        email_service=MagicMock(), storage_path_alerts=str(tmp_path / "alerts")
    )
    arguments = [] if job.startswith("_purge") else [datetime.now(UTC)]

    stats = await getattr(scheduler, job)(*arguments)

    assert not stats.get("error") and not stats.get("errors"), stats
    if model is not None:
        assert await _count(model) == left
