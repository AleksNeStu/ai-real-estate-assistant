"""SQLAlchemy async database setup."""

import asyncio
import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Request
from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)
from sqlalchemy.orm import DeclarativeBase

from config.settings import AppSettings, get_settings

logger = logging.getLogger(__name__)

# How long a request waits for its audit entry to be written into its own
# transaction before it commits without it. The write is a single row; the
# wait exists so the session is not closed under the write.
_AUDIT_WRITE_TIMEOUT_SECONDS = 5.0

# Naming convention for constraints
convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=convention)


class Base(DeclarativeBase):
    """Base class for SQLAlchemy models."""

    metadata = metadata


def get_database_url() -> str:
    """Get database URL from settings or environment."""
    settings = get_settings()
    db_url = settings.database_url or os.getenv("DATABASE_URL")

    if db_url:
        return db_url

    # Default to SQLite in data directory
    data_dir = Path(settings.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    return f"sqlite+aiosqlite:///{data_dir.as_posix()}/auth.db"


# Create async engine
_engine = None
_session_factory = None


def _is_memory_sqlite(db_url: str) -> bool:
    """Whether this URL names an in-memory SQLite database.

    Such a database carries one shared connection (SQLAlchemy's StaticPool),
    which rejects the pool-sizing arguments outright. There is no pool to
    shape, so the caller passes none.
    """
    if not db_url.startswith("sqlite"):
        return False
    from sqlalchemy.engine import make_url

    database = make_url(db_url).database
    return not database or database == ":memory:"


def _pool_kwargs(db_url: str, settings: AppSettings) -> dict[str, int]:
    """The pool shape for this engine.

    A SQLite FILE has one writer. A pool that may open connections beyond
    its own size only adds contenders for that file's write lock, so the
    SQLite path opens no overflow: the pool size is the number of
    connections the file ever sees. The pool CLASS is the dialect's
    business - SQLAlchemy's aiosqlite dialect has used a queue pool for a
    file database since 2.0.38 (measured on 2.1.8) - but the SIZING is
    the application's, and that is what this decides.

    A server database has many writers, so it keeps the configured
    overflow: there the pool is the concurrency limit, not a hint. An
    in-memory SQLite database has no pool to size and takes no arguments.
    """
    if _is_memory_sqlite(db_url):
        return {}
    max_overflow = 0 if db_url.startswith("sqlite") else settings.db_max_overflow
    return {
        "pool_size": settings.db_pool_size,
        "max_overflow": max_overflow,
        "pool_timeout": settings.db_pool_timeout_seconds,
    }


# How long a write waits for the readers before it fails with "database is
# locked". A cold read of the price register takes half a minute, and the
# default five seconds lost the demo's agents and leads after a deploy.
SQLITE_BUSY_TIMEOUT_SECONDS = 90


def server_limits(db_url: str, settings: AppSettings) -> dict[str, str]:
    """How long PostgreSQL lets this application hold it up, in its own words (milliseconds).

    PostgreSQL waits for ever by default: one query that never ends, one lock
    nobody releases or one forgotten transaction then takes a connection of
    the pool with it, until none is left.
    """
    if not db_url.startswith("postgresql+asyncpg"):
        return {}
    return {
        "statement_timeout": str(settings.db_statement_timeout_seconds * 1000),
        "lock_timeout": str(settings.db_lock_timeout_seconds * 1000),
        "idle_in_transaction_session_timeout": str(
            settings.db_idle_transaction_timeout_seconds * 1000
        ),
    }


async def without_limits(connection: AsyncConnection | AsyncSession) -> None:
    """Lift the limits for one long job on this connection: an import, or a replica waiting for another one's upgrade.

    For this transaction only, so the connection goes back to the pool as it was.
    """
    dialect = (
        connection.get_bind().dialect
        if isinstance(connection, AsyncSession)
        else connection.dialect
    )
    if dialect.name != "postgresql":
        return
    for name in ("statement_timeout", "lock_timeout", "idle_in_transaction_session_timeout"):
        await connection.execute(text(f"SET LOCAL {name} = 0"))


def get_engine():
    """Get or create the async engine."""
    global _engine
    if _engine is None:
        db_url = get_database_url()
        settings = get_settings()
        # SQLite-specific settings
        connect_args = {}
        if db_url.startswith("sqlite"):
            connect_args = {
                "check_same_thread": False,
                "timeout": SQLITE_BUSY_TIMEOUT_SECONDS,
            }

        _engine = create_engine(
            db_url,
            echo=False,  # Set to True for SQL debugging
            connect_args=connect_args,
            **_pool_kwargs(db_url, settings),
            pool_recycle=settings.db_pool_recycle_seconds,
            pool_pre_ping=True,
        )
    return _engine


def create_engine(db_url: str, **kwargs) -> AsyncEngine:
    """Build an engine for the application schema.

    Every engine the application opens goes through here, so the schema's
    rules are the database's rules. An engine built anywhere else enforces
    them only by accident - and the accident is invisible until a child row
    outlives the parent it points at.

    The import is inside the function on purpose: the module attribute is
    then the one place an engine comes from, and a test that patches it
    patches the real seam.
    """
    from sqlalchemy.ext.asyncio import create_async_engine

    limits = server_limits(db_url, get_settings())
    if limits:
        connect_args = dict(kwargs.get("connect_args") or {})
        connect_args["server_settings"] = {**limits, **connect_args.get("server_settings", {})}
        kwargs["connect_args"] = connect_args
    engine = create_async_engine(db_url, **kwargs)
    enable_sqlite_foreign_keys(engine)
    return engine


def enable_sqlite_foreign_keys(engine) -> None:
    """Make SQLite enforce the foreign keys the schema declares.

    SQLite does not enforce them by default, and the difference is not
    academic: without the pragma an ON DELETE CASCADE never runs, so a child
    row outlives the parent it points at. The demo's re-seed deletes every
    user on startup, and the oauth_accounts links survived them - which left
    a sign-in that could never finish, for every account, forever.

    The pragma is per connection, so it has to be set on every new one.
    Postgres and every other server-side database enforce foreign keys
    already; this brings SQLite in line with them.
    """
    from sqlalchemy import event

    if not _is_sqlite(engine):
        return

    @event.listens_for(engine.sync_engine, "connect")
    def _set_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


def _is_sqlite(engine) -> bool:
    """Whether this engine talks to SQLite.

    The answer comes from the engine, not from the URL that was asked for,
    so it follows the engine that was actually built. A mock engine - a
    test's stand-in - is not SQLite, and says so.
    """
    url = getattr(engine, "url", None)
    backend_name = getattr(url, "get_backend_name", None)
    if backend_name is None:
        return False
    return bool(backend_name() == "sqlite")


def get_session_factory():
    """Get or create the session factory."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )
    return _session_factory


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Dependency for getting async database sessions."""
    factory = get_session_factory()
    # The audit entry for a mutating request is written into this request's
    # own transaction, after the route has returned: the response is already
    # on the wire, but the transaction is not committed yet. The commit below
    # waits for that write, or the session would be closed under it - and a
    # write on a closed session opens a connection that nothing returns to
    # the pool.
    audit_written = asyncio.Event()
    request.state.db_audit_written = audit_written
    async with factory() as session:
        # The audit entry is written in this request's own transaction.
        # SQLite has one writer, and a second transaction would be a second
        # writer: the two would deadlock on the write lock. Publishing the
        # session lets the audit ride along with the request's commit.
        request.state.db_session = session
        try:
            yield session
            if getattr(request.state, "db_audit_pending", False):
                try:
                    await asyncio.wait_for(
                        audit_written.wait(), timeout=_AUDIT_WRITE_TIMEOUT_SECONDS
                    )
                except TimeoutError:
                    logger.warning(
                        "the audit entry for %s was not written in time", request.url.path
                    )
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            # The session is on its way out. Whoever comes after this point
            # has to use a session of its own: writing into this one would
            # open a connection that never goes back to the pool.
            request.state.db_session = None


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for database sessions outside of FastAPI dependencies."""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def standalone_session() -> AsyncGenerator[AsyncSession, None]:
    """A session in an engine of its own.

    Code that runs outside a request — a tool called from a worker thread —
    cannot share the request's session: a pooled connection belongs to the
    loop that opened it, and handing it to another loop fails. This opens an
    engine in the loop that uses it and closes it again afterwards.
    """
    db_url = get_database_url()
    connect_args = (
        {"check_same_thread": False, "timeout": SQLITE_BUSY_TIMEOUT_SECONDS}
        if db_url.startswith("sqlite")
        else {}
    )
    # The same pool shape the request path uses: this session opens the
    # SAME database, and two shapes for one database in one process is how
    # the sizing drifts apart.
    engine = create_engine(
        db_url,
        connect_args=connect_args,
        **_pool_kwargs(db_url, get_settings()),
    )
    try:
        factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )
        async with factory() as session:
            yield session
    finally:
        await engine.dispose()


async def init_db() -> None:
    """Create the tables, or bring those of an earlier release up to date."""
    from db.migrate import upgrade_schema

    await upgrade_schema(get_engine(), get_database_url())


async def close_db() -> None:
    """Close database connections."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
