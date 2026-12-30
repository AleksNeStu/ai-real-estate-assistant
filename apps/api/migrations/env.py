"""
Alembic environment configuration for async SQLAlchemy.

This module configures Alembic to work with async SQLAlchemy
for database migrations supporting both SQLite and PostgreSQL.
"""

import asyncio
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from db.database import get_database_url

# Import models to ensure they are registered with Base.metadata
from db.models import Base

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None and not config.attributes.get("keep_logging"):
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


# The chain of an extension keeps its version in a table of its own.
VERSION_TABLE = config.attributes.get("version_table", "alembic_version")


def get_url() -> str:
    """The database the application uses, unless the caller names another one."""
    return config.attributes.get("url") or get_database_url()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        version_table=VERSION_TABLE,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations with the given connection."""
    context.configure(
        connection=connection, target_metadata=target_metadata, version_table=VERSION_TABLE
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in 'online' mode with async engine.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    The migration engine deliberately does NOT enforce foreign keys, even on
    SQLite. A migration rebuilds a table - create the new one, copy the rows,
    drop the old one, rename - and on SQLite a DROP TABLE under enforced
    foreign keys fires ON DELETE CASCADE, which takes the child rows with
    it. Enforcing them here would make a migration silently delete data it
    was asked to move. The runtime engine enforces them; this one must not.
    """
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_url()

    # No limit on the work itself, only on the wait for a table somebody uses:
    # `db/migrate.py` tries again.
    connect_args = (
        {"server_settings": {"lock_timeout": os.getenv("DB_MIGRATE_LOCK_TIMEOUT_MS", "10000")}}
        if configuration["sqlalchemy.url"].startswith("postgresql+asyncpg")
        else {}
    )
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
