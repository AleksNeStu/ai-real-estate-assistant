"""A write waits for the readers of the database instead of failing."""

from unittest.mock import patch

import pytest
from sqlalchemy import text

from db import database


@pytest.mark.asyncio
async def test_a_connection_of_the_application_waits_for_the_readers(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "_engine", None)
    url = f"sqlite+aiosqlite:///{(tmp_path / 'app.db').as_posix()}"
    with patch.object(database, "get_database_url", return_value=url):
        engine = database.get_engine()
    try:
        async with engine.connect() as connection:
            waited = (await connection.execute(text("PRAGMA busy_timeout"))).scalar_one()
        assert waited == database.SQLITE_BUSY_TIMEOUT_SECONDS * 1000
        assert database.SQLITE_BUSY_TIMEOUT_SECONDS >= 60
    finally:
        await engine.dispose()
        monkeypatch.setattr(database, "_engine", None)
