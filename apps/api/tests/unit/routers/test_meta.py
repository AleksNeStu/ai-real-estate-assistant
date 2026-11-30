"""The repository metadata endpoint: cached, and never failing."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api.routers import meta


@pytest.fixture(autouse=True)
def _clean_cache(monkeypatch):
    meta._reset_cache()
    monkeypatch.delenv("BUILD_REPO", raising=False)
    yield
    meta._reset_cache()


def _app() -> FastAPI:
    app = FastAPI()
    app.include_router(meta.router, prefix="/api/v1")
    return app


async def _get() -> dict:
    async with AsyncClient(transport=ASGITransport(app=_app()), base_url="http://t") as client:
        response = await client.get("/api/v1/meta/repo")
    assert response.status_code == 200
    body: dict = response.json()
    return body


@pytest.mark.asyncio
async def test_returns_the_live_count_and_caches_it():
    fetch = AsyncMock(return_value=(1234, 56))
    with patch.object(meta, "_fetch", fetch):
        first = await _get()
        second = await _get()

    assert first == {
        "repo": "AleksNeStu/ai-real-estate-assistant",
        "repo_url": "https://github.com/AleksNeStu/ai-real-estate-assistant",
        "stars": 1234,
        "forks": 56,
    }
    assert second == first
    assert fetch.await_count == 1


@pytest.mark.asyncio
async def test_github_failure_still_answers_with_a_null_count():
    with patch.object(meta, "_fetch", AsyncMock(side_effect=RuntimeError("down"))):
        body = await _get()
    assert body["stars"] is None
    assert body["forks"] is None
    assert body["repo_url"].startswith("https://github.com/")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", meta.DEFAULT_REPO),
        ("someone/fork", "someone/fork"),
        ("https://github.com/someone/fork/", "someone/fork"),
        ("not-a-slug", meta.DEFAULT_REPO),
        ("a/b/c", meta.DEFAULT_REPO),
    ],
)
def test_repo_slug_reads_build_repo(monkeypatch, raw, expected):
    monkeypatch.setenv("BUILD_REPO", raw)
    assert meta.repo_slug() == expected
