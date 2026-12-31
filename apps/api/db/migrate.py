"""Bring the database of a deployment to the schema this version expects.

Three kinds of database arrive here:

- **empty** - the tables are created from the models and marked as current;
- **unversioned** - an earlier release created it with `create_all` and left
  no version behind. It gets what is missing, is marked, and then moves on;
- **versioned** - the pending migrations run.

A deployment that upgrades its database in a step of its own sets
`MIGRATE_ON_START=false` and runs `python -m db.migrate` first. The service then
changes nothing, and does not start on a schema that is behind.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncGenerator

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import Column, Connection, inspect, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from db.database import without_limits
from db.models import Base
from db.row_rules import install as install_row_rules
from extensions import Extension, load, own_tables

logger = logging.getLogger(__name__)

API_DIR = Path(__file__).resolve().parents[1]

# The last revision whose tables `create_all` used to build without leaving a
# version. A database from that time is adopted at this point.
LAST_UNVERSIONED = "e2b9d4f6a1c3"  # pragma: allowlist secret - a revision id
# The one change of that time which was not a new table: a link may be empty.
BEFORE_OPTIONAL_LINK = "b7f3c1a9d2e4"  # pragma: allowlist secret - a revision id
OPTIONAL_LINK = "c4d8f2a1b7e9"  # pragma: allowlist secret - a revision id

# Any number will do, as long as every replica asks for the same one.
_LOCK_ID = 7_201_455
# How long a process waits for another one to finish the upgrade of a SQLite file.
_LOCK_SECONDS = 600


# A migration that waits for a table makes every later query on it wait too. It
# lets go after a few seconds (`migrations/env.py`) and tries again; it runs in
# one transaction, so nothing is half done.
_LOCK_NOT_AVAILABLE = "55P03"
_LOCK_TRIES = 6
_LOCK_PAUSE_SECONDS = 10.0


class SchemaIsBehind(RuntimeError):
    """The database needs an upgrade, and this deployment does it elsewhere."""


def _config(url: str | None = None, extension: Extension | None = None) -> Config:
    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(API_DIR / "migrations"))
    if extension:
        config.set_main_option("version_locations", str(extension.migrations))
        config.set_main_option("path_separator", "newline")
        config.attributes["version_table"] = extension.version_table
    config.attributes["url"] = url
    # The application has its own logging; the migration run keeps it.
    config.attributes["keep_logging"] = True
    return config


def head(extension: Extension | None = None) -> str:
    """The latest revision of the migration chain."""
    return ScriptDirectory.from_config(_config(None, extension)).get_current_head() or ""


async def run(action: str, revision: str, url: str, extension: Extension | None = None) -> None:
    """Run one migration command.

    In a thread, because the migration environment starts an event loop of
    its own. It also opens an engine of its own, which does not enforce
    foreign keys: see `migrations/env.py`.
    """
    for attempt in range(1, _LOCK_TRIES + 1):
        try:
            await asyncio.to_thread(getattr(command, action), _config(url, extension), revision)
            return
        except DBAPIError as error:
            if (
                getattr(error.orig, "sqlstate", None) != _LOCK_NOT_AVAILABLE
                or attempt == _LOCK_TRIES
            ):
                raise
            logger.warning("A table is in use, attempt %s of %s.", attempt, _LOCK_TRIES)
            await asyncio.sleep(_LOCK_PAUSE_SECONDS)


def _version(connection: Connection, table: str = "alembic_version") -> str | None:
    context = MigrationContext.configure(connection, opts={"version_table": table})
    return context.get_current_revision()


def _create_tables(connection: Connection) -> None:
    """The application's own tables. An extension brings migrations for its own."""
    Base.metadata.create_all(connection, tables=own_tables())


def _add_missing_columns(connection: Connection) -> list[str]:
    """Give the tables of an earlier release the columns the models have since gained."""
    inspector = inspect(connection)
    operations = Operations(MigrationContext.configure(connection))
    added = []
    for table in own_tables():
        present = {column["name"] for column in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in present:
                continue
            # The rows already there have no value for it, so it cannot demand one.
            operations.add_column(
                table.name,
                Column(
                    column.name,
                    column.type,
                    server_default=column.server_default,  # type: ignore[arg-type]
                    nullable=column.nullable or column.server_default is None,
                ),
            )
            if column.default is not None and column.default.is_scalar:
                connection.execute(
                    table.update().where(column.is_(None)).values({column.name: column.default.arg})  # type: ignore[attr-defined]
                )
            added.append(f"{table.name}.{column.name}")
    return added


async def differences(engine: AsyncEngine) -> list[Any]:
    """What a migration would still have to change. Empty when the two agree.

    The table an extension keeps its version in belongs to no model, and it is
    not one to remove.
    """
    versions = {extension.version_table for extension in load()}
    options = {"include_name": lambda name, kind, _: kind != "table" or name not in versions}
    async with engine.connect() as connection:
        return await connection.run_sync(
            lambda sync: compare_metadata(
                MigrationContext.configure(sync, opts=options), Base.metadata
            )
        )


def _copy_sqlite(source: Path) -> None:
    """Keep the file as it was. The previous copy makes room for this one."""
    target = source.with_name(f"{source.name}.before-upgrade")
    target.unlink(missing_ok=True)
    original, copy = sqlite3.connect(source), sqlite3.connect(target)
    try:
        original.backup(copy)
    finally:
        original.close()
        copy.close()
    logger.info("The database was copied to %s before the upgrade.", target.name)


def _wait_for_file(path: Path) -> sqlite3.Connection:
    """Hold the lock of this file until the connection closes.

    It is a database of its own because the migrations write to the real one
    from other connections. The lock ends with the process, even a killed one.
    """
    lock = sqlite3.connect(
        path, timeout=_LOCK_SECONDS, isolation_level=None, check_same_thread=False
    )
    try:
        lock.execute("BEGIN EXCLUSIVE")
    except sqlite3.Error:
        lock.close()
        raise
    return lock


@asynccontextmanager
async def _one_replica_at_a_time(engine: AsyncEngine) -> AsyncGenerator[None, None]:
    """Replicas start together; one upgrades and the others wait for it."""
    if engine.dialect.name == "sqlite":
        lock = await asyncio.to_thread(_wait_for_file, Path(f"{engine.url.database}.upgrade-lock"))
        try:
            yield
        finally:
            lock.close()
        return
    if engine.dialect.name != "postgresql":
        yield
        return
    async with engine.connect() as connection:
        # This connection waits for the other replica and then idles while the
        # migrations run on another one: the limits of a request would end both.
        await without_limits(connection)
        await connection.execute(text("SELECT pg_advisory_lock(:id)"), {"id": _LOCK_ID})
        try:
            yield
        finally:
            await connection.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": _LOCK_ID})


async def _upgrade_application(engine: AsyncEngine, url: str) -> None:
    async with engine.connect() as connection:
        has_tables = await connection.run_sync(lambda sync: inspect(sync).has_table("users"))
        version = await connection.run_sync(_version)

    if version == head():
        return
    _allow_upgrade("The database", version, head())

    if not has_tables:
        async with engine.begin() as connection:
            await connection.run_sync(_create_tables)
            await connection.run_sync(install_row_rules)
        await run("stamp", "head", url)
        return

    if engine.dialect.name == "sqlite":
        await asyncio.to_thread(_copy_sqlite, Path(str(engine.url.database)))

    if version is None:
        async with engine.begin() as connection:
            await connection.run_sync(_create_tables)
            added = await connection.run_sync(_add_missing_columns)
        logger.info("Adopting a database without a version. Columns added: %s", added or "none")
        await run("stamp", BEFORE_OPTIONAL_LINK, url)
        await run("upgrade", OPTIONAL_LINK, url)
        await run("stamp", LAST_UNVERSIONED, url)

    await run("upgrade", "head", url)
    logger.info("The database schema was upgraded from %s to %s.", version, head())


async def _upgrade_extension(engine: AsyncEngine, url: str, extension: Extension) -> None:
    async with engine.connect() as connection:
        version = await connection.run_sync(_version, extension.version_table)
    latest = head(extension)
    if version == latest:
        return
    _allow_upgrade(f"The database of {extension.name}", version, latest)
    await run("upgrade", "head", url, extension)
    logger.info("The schema of %s was upgraded from %s to %s.", extension.name, version, latest)


def _allow_upgrade(what: str, version: str | None, needed: str) -> None:
    """Stop here when this deployment upgrades its database in a step of its own."""
    if os.getenv("MIGRATE_ON_START", "true").strip().lower() in {"0", "false", "no", "off"}:
        raise SchemaIsBehind(
            f"{what} is at {version or 'no version'} and this release needs {needed}. "
            "Run `python -m db.migrate` first, or remove MIGRATE_ON_START=false."
        )


async def upgrade_schema(engine: AsyncEngine, url: str) -> None:
    """Create or upgrade the schema. Safe to call on every start."""
    if engine.dialect.name == "sqlite" and engine.url.database in (None, "", ":memory:"):
        # Nothing outlives the process, so there is no version to keep.
        load()
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        return

    async with _one_replica_at_a_time(engine):
        await _upgrade_application(engine, url)
        for extension in load():
            if extension.migrations:
                await _upgrade_extension(engine, url, extension)


async def _main() -> None:
    """The upgrade as a step of its own: `python -m db.migrate`."""
    from db.database import get_database_url, get_engine

    os.environ["MIGRATE_ON_START"] = "true"
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    engine = get_engine()
    await upgrade_schema(engine, get_database_url())
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
