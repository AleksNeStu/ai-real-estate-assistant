"""An anonymous caller must not be able to drain the operator's model key.

Three things hold that line: the address the limit is counted against cannot be
chosen by the caller, the whole demo has a daily budget no matter how many
addresses call, and every endpoint that reaches the model goes through the guard.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from starlette.requests import Request

from utils import free_tier
from utils.free_tier import FreeTierRateLimiter, client_ip, llm_spend_guard, model_refusal
from utils.model_errors import ModelBudgetSpent, VisitorLimitReached


def _request(headers: dict[str, str] | None = None, cookies: str = "") -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    if cookies:
        raw.append((b"cookie", cookies.encode()))
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/",
        "headers": raw,
        "client": ("10.0.0.9", 1234),
    }
    return Request(scope)


def _settings(**overrides):
    base = {"llm_test_double": False, "demo_api_key_bypass": True}
    base.update(overrides)
    return SimpleNamespace(**base)


class TestClientIp:
    def test_edge_header_wins_over_a_browser_supplied_forwarded_for(self):
        request = _request({"cf-connecting-ip": "203.0.113.5", "x-forwarded-for": "198.51.100.1"})
        assert client_ip(request) == "203.0.113.5"

    def test_forwarded_for_is_the_fallback(self):
        # Read from the right, skipping the deployment's own network: the
        # 10.x hop is an internal proxy, the next one is the visitor.
        assert client_ip(_request({"x-forwarded-for": "198.51.100.1, 10.0.0.1"})) == "198.51.100.1"

    def test_socket_is_the_last_resort(self):
        assert client_ip(_request()) == "10.0.0.9"


class TestGlobalBudget:
    def test_many_addresses_cannot_exceed_the_budget(self):
        limiter = FreeTierRateLimiter(hourly_limit=100, daily_limit=100, global_daily_budget=5)

        async def run() -> list[bool]:
            return [(await limiter.check(f"ip-{i}"))[0] for i in range(8)]

        results = asyncio.run(run())

        assert results == [True] * 5 + [False] * 3

    def test_the_reason_names_the_budget(self):
        limiter = FreeTierRateLimiter(global_daily_budget=1)

        async def run():
            await limiter.check("a")
            return await limiter.check("b")

        allowed, reason, retry_after = asyncio.run(run())

        assert allowed is False
        assert reason == "Demo daily budget exhausted"
        assert retry_after >= 1

    def test_a_request_with_three_model_calls_costs_three(self):
        limiter = FreeTierRateLimiter(global_daily_budget=5)

        async def run() -> list[bool]:
            return [(await limiter.check("a", cost=3))[0], (await limiter.check("b", cost=3))[0]]

        assert asyncio.run(run()) == [True, False]

    def test_a_question_nobody_answered_is_not_one_the_visitor_used(self):
        limiter = FreeTierRateLimiter(hourly_limit=2, daily_limit=100, global_daily_budget=1)

        async def run():
            first = await limiter.check("a")
            second = await limiter.check("a")
            third = await limiter.check("a")
            return first, second, third

        first, second, third = asyncio.run(run())
        assert first[0] is True
        assert second[0] is False and second[1] == "Demo daily budget exhausted"
        assert third[0] is False and third[1] == "Demo daily budget exhausted"
        assert limiter.get_usage("a") == {"hourly_used": 1, "daily_used": 1}

    def test_zero_means_unlimited(self):
        limiter = FreeTierRateLimiter(hourly_limit=1000, daily_limit=1000, global_daily_budget=0)

        async def run() -> bool:
            return all([(await limiter.check(f"ip-{i}"))[0] for i in range(50)])

        assert asyncio.run(run()) is True

    def test_zero_lifts_the_windows_of_one_visitor_too(self):
        limiter = FreeTierRateLimiter(hourly_limit=0, daily_limit=0, global_daily_budget=0)

        async def run() -> bool:
            return all([(await limiter.check("a"))[0] for _ in range(50)])

        assert asyncio.run(run()) is True


class TestGuardDependency:
    @pytest.fixture(autouse=True)
    def _fresh_limiter(self, monkeypatch):
        monkeypatch.setattr(
            free_tier,
            "_rate_limiter",
            FreeTierRateLimiter(hourly_limit=100, daily_limit=100, global_daily_budget=2),
        )

    def test_a_spent_budget_says_so_and_when_it_opens_again(self, monkeypatch):
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings())
        guard = llm_spend_guard()

        async def run():
            for _ in range(3):
                await guard(_request())

        with pytest.raises(ModelBudgetSpent) as caught:
            asyncio.run(run())

        assert caught.value.status_code == 429
        assert caught.value.detail["code"] == "model_budget_spent"
        assert 86000 < caught.value.detail["retry_after"] <= 86401

    def test_an_endpoint_with_an_answer_of_its_own_goes_on_without_a_model(self, monkeypatch):
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings())
        guard = llm_spend_guard(refuse=False)
        requests = [_request() for _ in range(3)]

        async def run():
            for request in requests:
                await guard(request)

        asyncio.run(run())

        # The last admitted request keeps its model although it spent the
        # budget to the end; the one after it has none.
        assert model_refusal(requests[1]) is None
        assert isinstance(model_refusal(requests[2]), ModelBudgetSpent)

    def test_the_hourly_window_still_stops_an_anonymous_caller_with_429(self, monkeypatch):
        monkeypatch.setattr(
            free_tier,
            "_rate_limiter",
            FreeTierRateLimiter(hourly_limit=2, daily_limit=100, global_daily_budget=0),
        )
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings())
        guard = llm_spend_guard()

        async def run():
            for _ in range(3):
                await guard(_request())

        with pytest.raises(VisitorLimitReached) as caught:
            asyncio.run(run())

        assert caught.value.status_code == 429
        assert "Retry-After" in caught.value.headers

    def test_an_endpoint_without_a_guard_is_held_to_the_budget_too(self, monkeypatch):
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings())
        assert model_refusal(_request()) is None

        async def spend() -> None:
            limiter = free_tier.get_free_tier_rate_limiter()
            await limiter.check("a")
            await limiter.check("b")

        asyncio.run(spend())
        assert isinstance(model_refusal(_request()), ModelBudgetSpent)
        assert model_refusal(None) is None

    def test_a_visitor_with_their_own_key_spends_nothing_of_ours(self, monkeypatch):
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings())
        guard = llm_spend_guard()
        own = {"x-model-provider": "openai", "x-model-key": "sk-visitor-key"}

        async def run():
            for _ in range(5):
                await guard(_request(own))

        asyncio.run(run())
        assert model_refusal(_request()) is None

    def test_a_signed_in_caller_has_no_window_and_shares_the_budget(self, monkeypatch):
        """Registering must not be all it takes to spend the key without an end."""
        from core.jwt import create_access_token

        monkeypatch.setattr(
            free_tier,
            "_rate_limiter",
            FreeTierRateLimiter(hourly_limit=1, daily_limit=1, global_daily_budget=4),
        )

        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings())
        guard = llm_spend_guard()
        # A verified token, not any string after "Bearer".
        token = create_access_token("user-1")

        async def run():
            for _ in range(4):
                await guard(_request({"authorization": f"Bearer {token}"}))
            with pytest.raises(ModelBudgetSpent):
                await guard(_request({"authorization": f"Bearer {token}"}))

        asyncio.run(run())

    def test_a_forged_token_is_counted(self, monkeypatch):
        monkeypatch.setattr(
            free_tier,
            "_rate_limiter",
            FreeTierRateLimiter(hourly_limit=2, daily_limit=100, global_daily_budget=0),
        )
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings())
        guard = llm_spend_guard()

        async def run():
            for _ in range(5):
                await guard(_request({"authorization": "Bearer abc"}))

        with pytest.raises(VisitorLimitReached):
            asyncio.run(run())

    def test_the_double_costs_nothing_so_nothing_is_counted(self, monkeypatch):
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings(llm_test_double=True))
        guard = llm_spend_guard()

        async def run():
            for _ in range(5):
                await guard(_request())

        asyncio.run(run())

    def test_a_private_deployment_keeps_its_own_traffic(self, monkeypatch):
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings(demo_api_key_bypass=False))
        guard = llm_spend_guard()

        async def run():
            for _ in range(5):
                await guard(_request())

        asyncio.run(run())


class TestEveryModelEndpointIsGuarded:
    """The four endpoints that had no cap must carry the guard."""

    @pytest.mark.parametrize(
        "path",
        [
            "/rag/qa",
            "/tools/generate-listing",
            "/tools/price-forecast",
            "/tools/neighborhood-summary",
        ],
    )
    def test_route_has_the_guard(self, path):
        from api.main import app

        def every_route(routes):
            # FastAPI 0.163 keeps an included router as one _IncludedRouter
            # entry in app.routes; its own routes sit on original_router.
            for r in routes:
                inner = getattr(r, "original_router", None)
                if inner is not None:
                    yield from every_route(inner.routes)
                else:
                    yield r

        route = next(r for r in every_route(app.routes) if getattr(r, "path", "").endswith(path))
        names = [getattr(d.call, "__qualname__", "") for d in route.dependant.dependencies]
        assert any("llm_spend_guard" in n for n in names), names
