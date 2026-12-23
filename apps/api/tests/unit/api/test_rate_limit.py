"""
Tests for rate limiting middleware.
"""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api.middleware.rate_limit import (
    RateLimitMiddleware,
    SlidingWindowRateLimiter,
    add_rate_limit_middleware,
)


class TestSlidingWindowRateLimiter:
    """Test the sliding window rate limiter core logic."""

    @pytest.mark.asyncio
    async def test_allows_within_limit(self):
        limiter = SlidingWindowRateLimiter(default_rpm=5)
        for _ in range(5):
            allowed, retry = await limiter.is_allowed("1.2.3.4", 5)
            assert allowed is True
            assert retry == 0

    @pytest.mark.asyncio
    async def test_blocks_over_limit(self):
        limiter = SlidingWindowRateLimiter(default_rpm=3)
        for _ in range(3):
            await limiter.is_allowed("1.2.3.4", 3)
        allowed, retry = await limiter.is_allowed("1.2.3.4", 3)
        assert allowed is False
        assert retry > 0

    @pytest.mark.asyncio
    async def test_different_ips_independent(self):
        limiter = SlidingWindowRateLimiter(default_rpm=2)
        await limiter.is_allowed("1.1.1.1", 2)
        await limiter.is_allowed("1.1.1.1", 2)
        # IP 2 should still be allowed
        allowed, _ = await limiter.is_allowed("2.2.2.2", 2)
        assert allowed is True

    @pytest.mark.asyncio
    async def test_get_stats(self):
        limiter = SlidingWindowRateLimiter(default_rpm=100)
        stats = limiter.get_stats()
        assert stats["enabled"] is True
        assert stats["default_rpm"] == 100
        assert stats["tracked_ips"] == 0


class TestRateLimitMiddleware:
    """Test the middleware integration with FastAPI."""

    @pytest.fixture
    async def rate_limited_client(self):
        app = FastAPI()
        limiter = SlidingWindowRateLimiter(default_rpm=5)
        app.state.rate_limiter = limiter
        app.add_middleware(RateLimitMiddleware, limiter=limiter)

        @app.get("/test")
        async def test_endpoint():
            return {"ok": True}

        @app.get("/health")
        async def health():
            return {"status": "ok"}

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client

    @pytest.mark.asyncio
    async def test_allows_requests_within_limit(self, rate_limited_client):
        for _ in range(5):
            resp = await rate_limited_client.get("/test")
            assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_returns_429_over_limit(self, rate_limited_client):
        for _ in range(5):
            await rate_limited_client.get("/test")
        resp = await rate_limited_client.get("/test")
        assert resp.status_code == 429
        assert "Retry-After" in resp.headers
        assert resp.headers["X-RateLimit-Remaining"] == "0"

    @pytest.mark.asyncio
    async def test_health_endpoint_not_rate_limited(self, rate_limited_client):
        """Health endpoint should bypass rate limiting."""
        for _ in range(10):
            resp = await rate_limited_client.get("/health")
            assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_rate_limit_headers_on_success(self, rate_limited_client):
        resp = await rate_limited_client.get("/test")
        assert "X-RateLimit-Limit" in resp.headers
        assert resp.headers["X-RateLimit-Limit"] == "5"

    @pytest.mark.asyncio
    async def test_429_response_is_json(self, rate_limited_client):
        for _ in range(5):
            await rate_limited_client.get("/test")
        resp = await rate_limited_client.get("/test")
        assert resp.status_code == 429
        body = resp.json()
        assert "detail" in body

    @pytest.mark.asyncio
    async def test_add_rate_limit_middleware(self):
        """Test the add_rate_limit_middleware helper."""
        app = FastAPI()
        add_rate_limit_middleware(app)
        assert hasattr(app.state, "rate_limiter")
        assert app.state.rate_limiter.default_rpm > 0
        assert app.state.rate_limiter.get_stats()["enabled"] is True


class TestTheBucketKey:
    """The browser cannot pick its own bucket."""

    @pytest.mark.asyncio
    async def test_a_visitor_who_looked_around_can_still_sign_up(self, monkeypatch):
        """Ten sign-ups a minute are ten sign-ups, not ten requests of any kind."""
        from config.settings import get_settings

        monkeypatch.setattr(get_settings(), "api_rate_limit_enabled", True, raising=False)
        app = FastAPI()
        app.add_middleware(RateLimitMiddleware, limiter=SlidingWindowRateLimiter(default_rpm=600))

        @app.get("/api/v1/properties")
        @app.post("/api/v1/auth/register")
        async def anything():
            return {"ok": True}

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            for _ in range(30):
                assert (await client.get("/api/v1/properties")).status_code == 200
            codes = [(await client.post("/api/v1/auth/register")).status_code for _ in range(11)]

        assert codes == [200] * 10 + [429]

    @pytest.mark.asyncio
    async def test_rotating_the_left_most_forwarded_hop_does_not_escape(self, monkeypatch):
        from config.settings import get_settings

        monkeypatch.setattr(get_settings(), "api_rate_limit_enabled", True, raising=False)
        app = FastAPI()
        limiter = SlidingWindowRateLimiter(default_rpm=2)
        app.add_middleware(RateLimitMiddleware, limiter=limiter)
        monkeypatch.setattr(RateLimitMiddleware, "_get_limit_for_path", lambda self, path: 2)

        @app.get("/x")
        async def x():
            return {"ok": True}

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            codes = [
                (
                    await client.get("/x", headers={"x-forwarded-for": f"9.9.9.{i}, 203.0.113.50"})
                ).status_code
                for i in range(3)
            ]
        assert codes == [200, 200, 429]

    @pytest.mark.asyncio
    async def test_quiet_addresses_are_swept(self, monkeypatch):
        import api.middleware.rate_limit as rl

        limiter = SlidingWindowRateLimiter(default_rpm=5)
        await limiter.is_allowed("1.1.1.1", 5)
        assert limiter.get_stats()["tracked_ips"] == 1

        real = rl.time.monotonic
        monkeypatch.setattr(rl.time, "monotonic", lambda: real() + 3 * rl.WINDOW_SECONDS)
        await limiter.is_allowed("2.2.2.2", 5)
        assert limiter.get_stats()["tracked_ips"] == 1
