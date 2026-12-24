"""The whole application on a database of its own, and people signed in to it.

Every request has a session of its own, as in a deployment, so two of them can
meet. The database is a SQLite file. With TEST_POSTGRES_URL, the address of a
server the test may create databases on, it is PostgreSQL.
"""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from api.main import app
from config.settings import get_settings
from core.jwt import create_access_token
from db.database import Base, create_engine
from db.migrate import upgrade_schema
from db.models import User

Sessions = async_sessionmaker[AsyncSession]

SERVER = os.getenv("TEST_POSTGRES_URL", "")


async def _on_the_server(statement: str) -> None:
    server = create_async_engine(SERVER, isolation_level="AUTOCOMMIT")
    async with server.connect() as connection:
        await connection.execute(text(statement))
    await server.dispose()


@asynccontextmanager
async def open_database(folder: Path) -> AsyncIterator[Sessions]:
    if SERVER:
        name = f"test_{uuid4().hex}"
        await _on_the_server(f"CREATE DATABASE {name}")
        url = make_url(SERVER).set(database=name).render_as_string(hide_password=False)
        engine = create_engine(url)
        await upgrade_schema(engine, url)
    else:
        engine = create_engine(
            f"sqlite+aiosqlite:///{(folder / 'site.db').as_posix()}", connect_args={"timeout": 30}
        )
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    await engine.dispose()
    if SERVER:
        await _on_the_server(f"DROP DATABASE {name} WITH (FORCE)")


class WholeSite(AsyncClient):
    """The application, as whoever is named sees it."""

    sessions: Sessions

    async def as_(self, person: str, method: str, path: str, **request: Any) -> Response:
        token = create_access_token(subject=person, roles=["agent"])
        headers = {"Authorization": f"Bearer {token}", "X-API-Key": os.environ["API_ACCESS_KEY"]}
        return await self.request(method, f"/api/v1{path}", headers=headers, **request)

    async def settle(self, **people: str) -> None:
        """Give each of them an account with this role."""
        async with self.sessions() as session:
            session.add_all(
                User(
                    id=name,
                    email=f"{name}@example.com",
                    full_name=name.title(),
                    role=role,
                    is_active=True,
                    is_verified=True,
                )
                for name, role in people.items()
            )
            await session.commit()


@asynccontextmanager
async def whole_site(folder: Path, monkeypatch: Any) -> AsyncIterator[WholeSite]:
    # The application is one for all the tests of a process: what another one replaced
    # in it and did not put back is not for this site.
    monkeypatch.setattr(app, "dependency_overrides", {})
    # One address sends everything here, more often than a person would.
    monkeypatch.setattr(get_settings(), "api_rate_limit_enabled", False)
    monkeypatch.setattr(app.state.rate_limiter, "default_rpm", 1_000_000)
    async with open_database(folder) as sessions:
        for reader in ("db.database", "api.middleware.audit"):
            monkeypatch.setattr(f"{reader}.get_session_factory", lambda: sessions)
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with WholeSite(transport=transport, base_url="http://test") as site:
            site.sessions = sessions
            yield site
