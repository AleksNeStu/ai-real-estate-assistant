"""The address of a shared shortlist is a key. A key does not belong in a record."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api.middleware.audit import AuditMiddleware

pytestmark = pytest.mark.asyncio


async def test_an_answer_to_a_shortlist_leaves_the_link_out_of_the_audit_log(monkeypatch):
    recorded: list[str] = []

    async def keep(self, entry):
        recorded.append(entry["resource"])

    monkeypatch.setattr(AuditMiddleware, "_write_entry", keep)
    app = FastAPI()
    app.add_middleware(AuditMiddleware)

    @app.put("/{path:path}")
    async def anything(path: str):
        return {}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.put("/api/v1/shortlists/shared/the-secret/items/1")
        await client.put("/api/v1/shortlists/1")

    assert recorded == ["/api/v1/shortlists/1"]
