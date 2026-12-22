"""Bring the database of a deployment to the schema this version expects.

Three kinds of database arrive here:

- **empty** - the tables are created from the models and marked as current;
- **unversioned** - an earlier release created it with `create_all` and left
  no version behind. It gets what is missing, is marked, and then moves on;
- **versioned** - the pending migrations run.

A deployment that upgrades its database in a step of its own sets
`MIGRATE_ON_START=false`. The service then changes nothing, and does not start
on a schema that is behind.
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
from sqlalchemy.ext.asyncio import AsyncEngine

from db.models import Base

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


class SchemaIsBehind(RuntimeError):
    """The database needs an upgrade, and this deployment does it elsewhere."""


def _config(url: str | None = None) -> Config:
    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(API_DIR / "migrations"))
    config.attributes["url"] = url
    # The application has its own logging; the migration run keeps it.
    config.attributes["keep_logging"] = True
    return config


def head() -> str:
    """The latest revision of the migration chain."""
    return ScriptDirectory.from_config(_config()).get_current_head() or ""


async def run(action: str, revision: str, url: str) -> None:
    """Run one migration command.

    In a thread, because the migration environment starts an event loop of
    its own. It also opens an engine of its own, which does not enforce
    foreign keys: see `migrations/env.py`.
    """
    await asyncio.to_thread(getattr(command, action), _config(url), revision)


def _describe(connection: Connection) -> tuple[bool, str | None]:
    """Whether the database has our tables, and the version it is marked with."""
    has_tables = inspect(connection).has_table("users")
    return has_tables, MigrationContext.configure(connection).get_current_revision()


def _add_missing_columns(connection: Connection) -> list[str]:
    """Give the tables of an earlier release the columns the models have since gained."""
    inspector = inspect(connection)
    operations = Operations(MigrationContext.configure(connection))
    added = []
    for table in Base.metadata.sorted_tables:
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
    """What a migration would still have to change. Empty when the two agree."""
    async with engine.connect() as connection:
        return await connection.run_sync(
            lambda sync: compare_metadata(MigrationContext.configure(sync), Base.metadata)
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


@asynccontextmanager
async def _one_replica_at_a_time(engine: AsyncEngine) -> AsyncGenerator[None, None]:
    """Replicas start together; one upgrades and the others wait for it."""
    if engine.dialect.name != "postgresql":
        yield
        return
    async with engine.connect() as connection:
        await connection.execute(text("SELECT pg_advisory_lock(:id)"), {"id": _LOCK_ID})
        try:
            yield
        finally:
            await connection.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": _LOCK_ID})


async def upgrade_schema(engine: AsyncEngine, url: str) -> None:
    """Create or upgrade the schema. Safe to call on every start."""
    if engine.dialect.name == "sqlite" and engine.url.database in (None, "", ":memory:"):
        # Nothing outlives the process, so there is no version to keep.
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        return

    async with _one_replica_at_a_time(engine):
        async with engine.connect() as connection:
            has_tables, version = await connection.run_sync(_describe)

        if version == head():
            return
        if os.getenv("MIGRATE_ON_START", "true").strip().lower() in {"0", "false", "no", "off"}:
            raise SchemaIsBehind(
                f"The database is at {version or 'no version'} and this release needs {head()}. "
                "Run `alembic upgrade head` first, or remove MIGRATE_ON_START=false."
            )

        if not has_tables:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            await run("stamp", "head", url)
            return

        if engine.dialect.name == "sqlite":
            await asyncio.to_thread(_copy_sqlite, Path(str(engine.url.database)))

        if version is None:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
                added = await connection.run_sync(_add_missing_columns)
            logger.info("Adopting a database without a version. Columns added: %s", added or "none")
            await run("stamp", BEFORE_OPTIONAL_LINK, url)
            await run("upgrade", OPTIONAL_LINK, url)
            await run("stamp", LAST_UNVERSIONED, url)

        await run("upgrade", "head", url)
        logger.info("The database schema was upgraded from %s to %s.", version, head())
