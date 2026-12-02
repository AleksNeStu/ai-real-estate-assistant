"""A sync cannot outlive the process that started it.

The demo's register catalogue stopped coming back because of it: the roll
that brought the provider back replaced the deployment in the middle of a
sync of the register of Warszawa, and the source was left in `syncing`. Every
later request to sync it answers 409 - the source is blocked, and nothing
says why. The startup gives those sources back.
"""

from datetime import UTC, datetime, timedelta

from api.routers.data_sources import release_interrupted_syncs
from db.models import DataSourceDB, DataSourceSyncHistory


def _source(source_id: str, status: str, minutes_ago: float) -> DataSourceDB:
    """A data source with the status and the age a row carries."""
    return DataSourceDB(
        id=source_id,
        name=f"the register of {source_id}",
        source_type="register",
        config={"city": source_id, "limit": 100},
        status=status,
        updated_at=datetime.now(UTC) - timedelta(minutes=minutes_ago),
    )


async def test_a_source_left_syncing_by_a_dead_process_is_freed(db_session):
    """The source answers a sync request again, and says what happened."""
    stale = _source("warszawa", "syncing", minutes_ago=30)
    db_session.add(stale)
    await db_session.commit()

    freed = await release_interrupted_syncs(db_session)

    assert freed == 1
    await db_session.refresh(stale)
    assert stale.status == "error"
    assert stale.last_error is not None
    assert "interrupted" in stale.last_error


async def test_a_source_that_is_syncing_right_now_is_left_alone(db_session):
    """A sync that is running is not freed - it is running."""
    running = _source("krakow", "syncing", minutes_ago=0)
    db_session.add(running)
    await db_session.commit()

    freed = await release_interrupted_syncs(db_session)

    assert freed == 0
    await db_session.refresh(running)
    assert running.status == "syncing"


async def test_a_source_that_is_settled_is_left_alone(db_session):
    """Only the sources that cannot be running any more are touched."""
    settled = _source("gdansk", "active", minutes_ago=30)
    db_session.add(settled)
    await db_session.commit()

    freed = await release_interrupted_syncs(db_session)

    assert freed == 0
    await db_session.refresh(settled)
    assert settled.status == "active"


async def test_the_history_of_the_interrupted_run_is_settled(db_session):
    """The row of the run that died does not say 'running' for ever."""
    stale = _source("poznan", "syncing", minutes_ago=30)
    db_session.add(stale)
    await db_session.commit()
    record = DataSourceSyncHistory(
        id="sync-1",
        data_source_id="poznan",
        started_at=datetime.now(UTC) - timedelta(minutes=30),
        status="running",
    )
    db_session.add(record)
    await db_session.commit()

    await release_interrupted_syncs(db_session)

    await db_session.refresh(record)
    assert record.status == "failed"
    assert record.completed_at is not None
    assert record.error_message is not None
