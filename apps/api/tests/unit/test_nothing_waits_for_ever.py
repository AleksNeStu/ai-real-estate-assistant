"""A stop finishes the open requests, and no query, lock or transaction holds the database for ever."""

import asyncio
import os
import signal
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from config.settings import get_settings
from db.database import create_engine, server_limits, without_limits

# An EMPTY throwaway PostgreSQL. The tests refuse a database that holds anything.
POSTGRES = os.getenv("TEST_EMPTY_POSTGRES_URL", "")
needs_postgres = pytest.mark.skipif(
    not POSTGRES, reason="TEST_EMPTY_POSTGRES_URL names no database"
)


@pytest.mark.asyncio
async def test_the_stop_signal_stays_with_the_server(monkeypatch):
    import api.main as main_mod

    monkeypatch.setattr(
        main_mod, "EmailServiceFactory", SimpleNamespace(create_from_env=lambda: None)
    )

    def of_the_server(_signum, _frame):
        raise AssertionError("not called here")

    before = signal.signal(signal.SIGTERM, of_the_server)
    try:
        await main_mod.startup_event()
        assert signal.getsignal(signal.SIGTERM) is of_the_server
    finally:
        signal.signal(signal.SIGTERM, before)


def test_only_a_server_database_gets_limits():
    settings = get_settings()
    assert server_limits("sqlite+aiosqlite:///x.db", settings) == {}
    assert server_limits("postgresql+asyncpg://host/name", settings) == {
        "statement_timeout": "60000",
        "lock_timeout": "10000",
        "idle_in_transaction_session_timeout": "300000",
    }


@needs_postgres
@pytest.mark.asyncio
async def test_a_query_that_never_ends_is_ended(monkeypatch):
    monkeypatch.setattr(get_settings(), "db_statement_timeout_seconds", 1)
    engine = create_engine(POSTGRES)
    try:
        async with engine.connect() as connection:
            with pytest.raises(DBAPIError, match="statement timeout"):
                await connection.execute(text("SELECT pg_sleep(5)"))
        async with engine.connect() as connection:
            await without_limits(connection)
            await connection.execute(text("SELECT pg_sleep(1.5)"))
            await connection.rollback()
            # Lifted for that one transaction, not for whoever gets the connection next.
            assert (await connection.execute(text("SHOW statement_timeout"))).scalar() == "1s"
    finally:
        await engine.dispose()


@needs_postgres
@pytest.mark.asyncio
async def test_an_upgrade_waits_for_a_table_in_use_and_for_another_replica(monkeypatch):
    """A table in use makes the migration let go and try again; a replica waits longer than any request may."""
    import db.migrate as migrate

    monkeypatch.setenv("DB_MIGRATE_LOCK_TIMEOUT_MS", "300")
    monkeypatch.setattr(migrate, "_LOCK_PAUSE_SECONDS", 0.5)
    monkeypatch.setattr(get_settings(), "db_lock_timeout_seconds", 1)
    engine = create_engine(POSTGRES)
    try:
        async with engine.connect() as connection:
            tables = await connection.execute(
                text("SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")
            )
            assert tables.scalar() == 0, "this test wants an empty database"
        await migrate.upgrade_schema(engine, POSTGRES)
        await migrate.run("downgrade", "-1", POSTGRES)

        async with engine.connect() as holder:
            await holder.execute(text("LOCK TABLE alembic_version IN ACCESS EXCLUSIVE MODE"))
            upgrade = asyncio.create_task(migrate.run("upgrade", "head", POSTGRES))
            await asyncio.sleep(1.2)
            assert not upgrade.done()
            await holder.rollback()
            await asyncio.wait_for(upgrade, 30)

        async def second_replica():
            async with migrate._one_replica_at_a_time(engine):
                return True

        async with migrate._one_replica_at_a_time(engine):
            waiting = asyncio.create_task(second_replica())
            await asyncio.sleep(1.8)
            assert not waiting.done()
        assert await asyncio.wait_for(waiting, 10)
    finally:
        await engine.dispose()
