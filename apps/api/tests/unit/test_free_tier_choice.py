"""A visitor chooses which provider answers, among the ones the deployment offers.

The open deployment answers through the free cascade. A visitor who wants an
aggregator, or a provider of a given region, may put one provider of that
cascade first: the cascade still falls through when the chosen one fails, so a
choice never costs the visitor an answer, and the answer names the provider
that actually answered. A provider outside the deployment's cascade is never
offered - the operator decides which keys the public may spend.
"""

from __future__ import annotations

from typing import Any, Optional
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.retrievers import BaseRetriever

from api.dependencies import get_vector_store
from api.routers import chat
from config.settings import get_settings
from utils import free_tier


class _FakeModel(BaseChatModel):
    answer: str = "answered"
    refuses: bool = False
    calls: int = 0
    model_name: str = "fake-model"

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
        self.calls += 1
        if self.refuses:
            raise RuntimeError("provider refused")
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.answer))])


class _EmptyRetriever(BaseRetriever):
    def _get_relevant_documents(self, query: str, *, run_manager: Any = None) -> list:
        return []


@pytest.fixture(autouse=True)
def _clean_provider_cache():
    free_tier.reset_free_tier_provider_cache()
    yield
    free_tier.reset_free_tier_provider_cache()


def _offer(monkeypatch, models: dict[str, _FakeModel]) -> None:
    """The deployment's cascade is exactly these fake providers, in this order."""
    settings = get_settings()
    monkeypatch.setattr(settings, "free_tier_enabled", True)
    monkeypatch.setattr(settings, "llm_test_double", False)
    monkeypatch.setattr(settings, "free_tier_provider_cascade", list(models))
    for name, model in models.items():
        monkeypatch.setitem(free_tier._PROVIDERS_BY_NAME, name, lambda model=model: model)


def _app() -> FastAPI:
    store = MagicMock()
    store.similarity_search_with_score.return_value = []
    store.get_stats.return_value = {"documents": 0}
    store.get_retriever.return_value = _EmptyRetriever()
    app = FastAPI()
    app.include_router(chat.free_router, prefix="/api/v1")
    app.dependency_overrides[get_vector_store] = lambda: store
    return app


async def _ask(app: FastAPI, body: dict) -> Any:
    transport = ASGITransport(app=app, client=("203.0.113.7", 40000))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post("/api/v1/chat/free", json=body)


@pytest.mark.asyncio
async def test_the_chosen_provider_answers_first_and_is_named(monkeypatch):
    groq = _FakeModel(answer="from groq")
    mistral = _FakeModel(answer="from mistral")
    _offer(monkeypatch, {"groq": groq, "mistral": mistral})

    response = await _ask(_app(), {"message": "hello", "provider": "mistral"})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provider"] == "mistral"
    assert mistral.calls >= 1
    assert groq.calls == 0, "the chosen provider answers before the rest of the cascade"


@pytest.mark.asyncio
async def test_a_failing_choice_falls_through_and_names_who_answered(monkeypatch):
    groq = _FakeModel(answer="from groq")
    mistral = _FakeModel(refuses=True)
    _offer(monkeypatch, {"groq": groq, "mistral": mistral})

    response = await _ask(_app(), {"message": "hello", "provider": "mistral"})

    assert response.status_code == 200, response.text
    assert response.json()["provider"] == "groq"


@pytest.mark.asyncio
async def test_without_a_choice_the_cascade_order_holds(monkeypatch):
    groq = _FakeModel(answer="from groq")
    mistral = _FakeModel(answer="from mistral")
    _offer(monkeypatch, {"groq": groq, "mistral": mistral})

    response = await _ask(_app(), {"message": "hello"})

    assert response.status_code == 200, response.text
    assert response.json()["provider"] == "groq"
    assert mistral.calls == 0


@pytest.mark.asyncio
async def test_a_provider_the_deployment_does_not_offer_is_refused(monkeypatch):
    _offer(monkeypatch, {"groq": _FakeModel()})

    response = await _ask(_app(), {"message": "hello", "provider": "openai"})

    assert response.status_code == 422
    assert "groq" in response.text


def test_the_choices_carry_a_region_and_never_a_key(monkeypatch):
    _offer(
        monkeypatch, {"openrouter": _FakeModel(), "mistral": _FakeModel(), "minimax": _FakeModel()}
    )

    choices = free_tier.free_tier_choices()

    assert [c["id"] for c in choices] == ["openrouter", "mistral", "minimax"]
    assert {c["id"]: c["region"] for c in choices} == {
        "openrouter": "aggregator",
        "mistral": "eu",
        "minimax": "cn",
    }
    assert all(set(c) == {"id", "label", "region"} for c in choices)


def test_a_provider_that_cannot_be_built_is_not_offered(monkeypatch):
    _offer(monkeypatch, {"groq": _FakeModel()})
    monkeypatch.setitem(free_tier._PROVIDERS_BY_NAME, "mistral", lambda: None)
    monkeypatch.setattr(get_settings(), "free_tier_provider_cascade", ["groq", "mistral"])

    assert [c["id"] for c in free_tier.free_tier_choices()] == ["groq"]


def test_the_double_offers_no_choice(monkeypatch):
    _offer(monkeypatch, {"groq": _FakeModel()})
    monkeypatch.setattr(get_settings(), "llm_test_double", True)

    assert free_tier.free_tier_choices() == []
