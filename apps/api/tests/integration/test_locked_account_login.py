"""A locked account is told to wait, and the wait ends.

SQLite hands a stored time back without its zone. The lock compared it with a time that
has one, so every sign-in to a locked account answered 500 and the lock never ended. The
unit tests use a stand-in for the user, which keeps the zone; this reads a stored one.
"""

import os
from datetime import UTC, datetime, timedelta
from typing import AsyncGenerator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-integration-tests")

from api.routers import auth_jwt  # noqa: E402
from config.settings import get_settings  # noqa: E402
from core.password import hash_password  # noqa: E402
from db.database import Base, create_engine, get_db  # noqa: E402
from db.models import User  # noqa: E402

EMAIL = "agent@example.com"
PASSWORD = "Right-Password-123"  # pragma: allowlist secret


@pytest.fixture
async def factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    engine = create_engine(
        "sqlite+aiosqlite:///:memory:", echo=False, connect_args={"check_same_thread": False}
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with sessions() as session:
        session.add(User(email=EMAIL, hashed_password=hash_password(PASSWORD), is_verified=True))
        await session.commit()
    yield sessions
    await engine.dispose()


async def _sign_in(sessions: async_sessionmaker[AsyncSession], password: str) -> int:
    app = FastAPI()
    app.include_router(auth_jwt.router, prefix="/api/v1")

    async def one_session_per_request() -> AsyncGenerator[AsyncSession, None]:
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = one_session_per_request
    auth_jwt._auth_rate_limits.clear()
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        answer = await client.post(
            "/api/v1/auth/login", json={"email": EMAIL, "password": password}
        )
    return answer.status_code


@pytest.mark.asyncio
async def test_a_locked_account_waits_and_then_signs_in(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    for _ in range(get_settings().auth_lockout_max_attempts):
        assert await _sign_in(factory, "wrong") == 401

    # The right password does not open a locked account.
    assert await _sign_in(factory, PASSWORD) == 423

    async with factory() as session:
        user = (await session.execute(select(User))).scalar_one()
        assert user.is_locked is True
        past = datetime.now(UTC) - timedelta(minutes=1)
        await session.execute(update(User).values(locked_until=past))
        await session.commit()

    assert await _sign_in(factory, PASSWORD) == 200
