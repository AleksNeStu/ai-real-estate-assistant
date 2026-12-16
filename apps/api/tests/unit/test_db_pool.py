"""The pool shape of the engine, per database kind.

SQLite has ONE writer per file. A pool that may open connections beyond
its own size only adds contenders for that file's write lock, so the
SQLite path opens no overflow: the pool size is the number of connections
the file ever sees. A server database has many writers, so it keeps the
configured overflow.

The pool CLASS is the dialect's business - SQLAlchemy's aiosqlite dialect
has used a queue pool for a file database since 2.0.38 (measured here on
2.1.8) - but the SIZING is the application's, and that is what these
tests pin.
"""

from __future__ import annotations

import pytest
from sqlalchemy import pool

from config.settings import get_settings
from db.database import _pool_kwargs, create_engine


@pytest.fixture
def settings():
    return get_settings()


def test_a_sqlite_file_opens_no_connection_beyond_its_pool(settings) -> None:
    """The overflow is where a second writer comes from."""
    kwargs = _pool_kwargs("sqlite+aiosqlite:////app/state/auth.db", settings)
    assert kwargs["max_overflow"] == 0, (
        "a SQLite file has one writer - an overflow pool only adds contenders "
        "for the file's write lock"
    )
    assert kwargs["pool_size"] == settings.db_pool_size


def test_a_server_database_keeps_the_configured_overflow(settings) -> None:
    """Many writers: the configured overflow is the point."""
    kwargs = _pool_kwargs("postgresql+asyncpg://user@host/db", settings)
    assert kwargs["max_overflow"] == settings.db_max_overflow
    assert kwargs["pool_size"] == settings.db_pool_size


def test_the_pool_timeout_is_the_configured_one(settings) -> None:
    """The wait for a connection is bounded by the setting, not by a default."""
    kwargs = _pool_kwargs("sqlite+aiosqlite:////app/state/auth.db", settings)
    assert kwargs["pool_timeout"] == settings.db_pool_timeout_seconds


def test_an_in_memory_sqlite_database_takes_no_pool_shape(settings) -> None:
    """StaticPool has no size to shape and rejects the sizing arguments."""
    for url in ("sqlite+aiosqlite:///:memory:", "sqlite+aiosqlite://"):
        assert _pool_kwargs(url, settings) == {}


def test_an_in_memory_sqlite_engine_builds_with_its_pool_shape(settings) -> None:
    """The shape helper's answer must be accepted by the engine it feeds."""
    engine = create_engine(
        "sqlite+aiosqlite:///:memory:",
        **_pool_kwargs("sqlite+aiosqlite:///:memory:", settings),
    )
    try:
        assert isinstance(engine.pool, pool.StaticPool)
    finally:
        import asyncio

        asyncio.run(engine.dispose())


def test_the_engine_a_sqlite_url_builds_carries_the_shape(tmp_path, settings) -> None:
    """The shape reaches the ENGINE, not only the helper."""
    engine = create_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'auth.db'}",
        **_pool_kwargs("sqlite+aiosqlite:////app/state/auth.db", settings),
    )
    try:
        assert isinstance(engine.pool, pool.AsyncAdaptedQueuePool)
        assert engine.pool.size() == settings.db_pool_size
        assert engine.pool._max_overflow == 0, (  # noqa: SLF001 - the pool's own attribute
            "the engine opens more connections to the file than the pool size"
        )
    finally:
        import asyncio

        asyncio.run(engine.dispose())
