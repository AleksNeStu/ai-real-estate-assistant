"""A visitor answers with their own provider key.

What has to hold: the key reaches the provider and nothing else - no log, no
error text, no cache; a request with a key costs the deployment nothing; and a
key that does not work is told to the visitor as what it is, instead of the
question being answered on somebody else's account.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.retrievers import BaseRetriever
from starlette.requests import Request

from api.dependencies import get_vector_store
from api.routers import chat
from config.settings import get_settings
from models import provider_factory
from models.provider_factory import ModelProviderFactory
from utils import free_tier
from utils.model_errors import OwnKeyInvalid
from utils.own_key import own_key_of, own_key_providers

KEY = "sk-visitor-0123456789"  # pragma: allowlist secret - a made-up key
OWN = {"X-Model-Provider": "openai", "X-Model-Key": KEY}


class _Model(BaseChatModel):
    """A model on somebody's account."""

    answer: str = "answered"
    refusal: Optional[Any] = None
    model_name: str = "visitor-model"

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        if self.refusal is not None:
            raise self.refusal
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.answer))])


class AuthenticationError(Exception):
    """What an OpenAI-compatible client raises for a bad key - with the key in it."""

    status_code = 401


class RateLimitError(Exception):
    status_code = 429


class _EmptyRetriever(BaseRetriever):
    def _get_relevant_documents(self, query: str, *, run_manager: Any = None) -> list:
        return []


@pytest.fixture
def deployment(monkeypatch):
    """An open deployment whose own answers are used up."""
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_test_double", False)
    monkeypatch.setattr(settings, "demo_api_key_bypass", True)
    monkeypatch.setattr(settings, "free_tier_enabled", True)
    monkeypatch.setattr(settings, "own_model_keys_enabled", True)
    monkeypatch.setattr(settings, "free_tier_provider_cascade", ["ours"])
    monkeypatch.setitem(free_tier._PROVIDERS_BY_NAME, "ours", lambda: _Model(answer="from ours"))
    limiter = free_tier.FreeTierRateLimiter(hourly_limit=50, daily_limit=50, global_daily_budget=1)
    monkeypatch.setattr(free_tier, "_rate_limiter", limiter)
    free_tier.reset_free_tier_provider_cache()
    yield limiter
    free_tier.reset_free_tier_provider_cache()


def _provider_answers(monkeypatch, model: _Model) -> list[dict[str, Any]]:
    """The provider factory hands out this model; returns how it was asked."""
    asked: list[dict[str, Any]] = []

    class _Provider:
        def list_models(self):
            return [MagicMock(id="visitor-model")]

        def create_model(self, **_kwargs):
            return model

    def _get(name, config=None, use_cache=True):
        asked.append({"name": name, "config": config, "use_cache": use_cache})
        return _Provider()

    monkeypatch.setattr(ModelProviderFactory, "get_provider", staticmethod(_get))
    return asked


async def _ask(path: str = "/api/v1/chat", headers: Optional[dict] = None, **body: Any) -> Any:
    store = MagicMock()
    store.get_retriever.return_value = _EmptyRetriever()
    app = FastAPI()
    app.include_router(chat.router, prefix="/api/v1")
    app.include_router(chat.free_router, prefix="/api/v1")
    app.dependency_overrides[get_vector_store] = lambda: store
    transport = ASGITransport(app=app, client=("203.0.113.7", 40000))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post(
            path, json={"message": "What is 17 plus 25?", **body}, headers=headers or {}
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/api/v1/chat", "/api/v1/chat/free"])
async def test_the_key_answers_after_the_free_answers_are_used_up(deployment, monkeypatch, path):
    asked = _provider_answers(monkeypatch, _Model(answer="42"))
    await deployment.check("somebody")

    without = await _ask(path)
    assert without.status_code == 429
    assert without.json()["detail"]["code"] == "model_budget_spent"
    assert int(without.headers["Retry-After"]) == without.json()["detail"]["retry_after"]

    answer = await _ask(path, OWN)

    assert answer.status_code == 200, answer.text
    assert answer.json()["response"] == "42"
    assert answer.json()["provider"] == "openai"
    # Built for this request with this key, and not kept.
    assert asked and all(
        call == {"name": "openai", "config": {"api_key": KEY}, "use_cache": False} for call in asked
    )
    assert deployment.get_usage("203.0.113.7")["hourly_used"] == 0

    if path == "/api/v1/chat":
        stream = await _ask(path, OWN, stream=True)
        assert '{"content": "42"}' in stream.text, stream.text
        assert '"provider": "openai"' in stream.text


@pytest.mark.asyncio
async def test_the_route_without_an_api_key_is_counted_on_a_private_deployment_too(
    deployment, monkeypatch
):
    monkeypatch.setattr(get_settings(), "demo_api_key_bypass", False)

    assert (await _ask("/api/v1/chat/free")).status_code == 200
    assert (await _ask("/api/v1/chat/free")).json()["detail"]["code"] == "model_budget_spent"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("refusal", "status", "code"),
    [
        (AuthenticationError(f"Incorrect API key provided: {KEY}"), 422, "own_key_refused"),
        (RateLimitError(f"quota of {KEY} exceeded"), 429, "own_key_limit"),
        (RuntimeError(f"boom {KEY}"), 503, "model_unavailable"),
    ],
)
async def test_a_key_that_does_not_work_is_told_and_never_quoted(
    deployment, monkeypatch, caplog, refusal, status, code
):
    _provider_answers(monkeypatch, _Model(refusal=refusal))

    with caplog.at_level(logging.DEBUG):
        answer = await _ask(headers=OWN)
        stream = await _ask(headers=OWN, stream=True)

    assert answer.status_code == status, answer.text
    assert answer.json()["detail"]["code"] == code
    event = next(
        json.loads(line[6:])
        for line in stream.text.splitlines()
        if line.startswith("data: ") and '"error"' in line
    )
    assert event["code"] == code
    assert "from ours" not in answer.text + stream.text, "the question fell through to our key"
    assert KEY not in answer.text + stream.text
    assert KEY not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [
        {"X-Model-Key": KEY},
        {"X-Model-Provider": "openai"},
        {"X-Model-Provider": "ollama", "X-Model-Key": KEY},
        {"X-Model-Provider": "nobody", "X-Model-Key": KEY},
        {"X-Model-Provider": "openai", "X-Model-Key": "short"},
        {"X-Model-Provider": "openai", "X-Model-Key": "sk with spaces inside"},
    ],
)
async def test_half_a_key_is_an_error_and_not_our_key(deployment, headers):
    answer = await _ask(headers=headers)

    assert answer.status_code == 422
    assert answer.json()["detail"]["code"] == "own_key_invalid"


@pytest.mark.asyncio
async def test_a_deployment_can_turn_it_off(deployment, monkeypatch):
    monkeypatch.setattr(get_settings(), "own_model_keys_enabled", False)

    assert own_key_providers() == []
    assert (await _ask(headers=OWN)).status_code == 422


def test_the_key_is_not_in_a_repr():
    request = Request(
        {
            "type": "http",
            "headers": [(name.lower().encode(), value.encode()) for name, value in OWN.items()],
        }
    )
    own = own_key_of(request)

    assert own is not None and own.key == KEY
    assert KEY not in repr(own)
    with pytest.raises(OwnKeyInvalid) as refused:
        own_key_of(Request({"type": "http", "headers": [(b"x-model-key", KEY.encode())]}))
    assert KEY not in str(refused.value) + repr(refused.value)


def test_the_provider_cache_does_not_keep_a_visitors_key():
    before = dict(provider_factory._instances)

    ModelProviderFactory.get_provider("openai", config={"api_key": KEY}, use_cache=False)

    assert provider_factory._instances == before


def test_the_error_reports_drop_the_header():
    from api.sentry_init import _before_send

    event = _before_send({"request": {"headers": {"X-Model-Key": KEY, "Accept": "*/*"}}}, {})

    assert event is not None
    assert KEY not in json.dumps(event)
