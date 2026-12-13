"""A provider that does not serve the named model answers with its own.

Task #196, at the integration level. The unit suite calls the resolver
directly; these tests let a real request travel the whole path - the route,
the dependency, the resolution, the provider - with only the provider
itself replaced.

The contract on trial:

- a deployment names ONE default model and may answer from several providers;
- a model id belongs to one of them;
- when the chosen provider refuses that id, the provider's own first choice
  answers instead of the request failing with a 500;
- a provider that publishes no catalogue keeps its refusal.
"""

import types
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

import api.dependencies as deps
from api.dependencies import get_vector_store
from api.main import app
from config.settings import get_settings

client = TestClient(app)

# The model a deployment names. It belongs to the provider it was written
# for, and to no other.
REFUSED_MODEL = "MiniMax-M3.1-Flash"


class _RefusingProvider:
    """A provider that serves only the models it publishes."""

    def __init__(self, models=("model-a", "model-b"), refuses=(REFUSED_MODEL,), broken=False):
        self.created = []
        self._models = [types.SimpleNamespace(id=model_id) for model_id in models]
        self._refuses = set(refuses)
        self._broken = broken

    def list_models(self):
        if self._broken:
            raise RuntimeError("the catalogue is unreachable")
        return self._models

    def create_model(self, model_id, temperature, max_tokens, **kwargs):
        if model_id in self._refuses:
            available = ", ".join(model.id for model in self._models)
            raise ValueError(f"Model '{model_id}' not available. Available: {available}")
        self.created.append({"model_id": model_id})
        return types.SimpleNamespace(model_id=model_id)


class _FakeStore:
    def get_retriever(self):
        return object()

    def get_properties_by_ids(self, property_ids):
        from langchain_core.documents import Document

        return [
            Document(
                page_content="a",
                metadata={"id": "p1", "city": "Krakow", "price": 100000, "rooms": 2},
            )
        ]


class _FakeAgent:
    def process_query(self, message):
        return {"answer": "ok", "source_documents": []}


@pytest.fixture
def a_deployment_that_names_another_providers_model(monkeypatch):
    """The deployment names a model its chosen provider does not serve.

    The deployment default is the whole point: one `DEFAULT_MODEL`, several
    possible providers, and a model id that belongs to one of them.
    """
    monkeypatch.setattr(deps.settings, "demo_llm_mode", False)
    monkeypatch.setattr(deps.settings, "enable_multi_key_fallback", False)
    monkeypatch.setattr(deps.settings, "default_provider", "openai")
    monkeypatch.setattr(deps.settings, "default_model", REFUSED_MODEL)
    # The resolver is cached on (provider, model, key), so a stale entry
    # from an earlier test would answer instead of this one.
    deps.clear_llm_cache()
    yield
    deps.clear_llm_cache()


def _ask_chat():
    return client.post(
        "/api/v1/chat",
        json={"message": "hello", "stream": False},
        headers={"X-API-Key": get_settings().api_access_key},
    )


def test_the_provider_answers_with_its_own_first_choice(
    a_deployment_that_names_another_providers_model,
):
    """The named model belongs to another provider. The answer still comes.

    The request used to fail with a 500 for a configuration mistake that has
    an obvious answer: the provider's own first choice - the rule that
    already applies when the deployment names no model at all.
    """
    provider = _RefusingProvider()

    with (
        patch("api.dependencies.ModelProviderFactory.get_provider", lambda *a, **k: provider),
        patch("api.routers.chat.create_hybrid_agent", lambda **k: _FakeAgent()),
    ):
        app.dependency_overrides[get_vector_store] = lambda: _FakeStore()
        try:
            response = _ask_chat()
        finally:
            app.dependency_overrides = {}

    assert response.status_code == 200, response.text
    assert provider.created, "the provider never built a model"
    assert provider.created[0]["model_id"] == "model-a", (
        f"the provider answered with a model it does not serve: {provider.created}"
    )


def test_a_provider_that_cannot_publish_a_catalogue_keeps_its_refusal(
    a_deployment_that_names_another_providers_model,
):
    """A runtime that publishes no catalogue has nothing to fall back to.

    The refusal is the answer then: it names the models the provider does
    serve, and nothing is built from a model it does not.
    """
    provider = _RefusingProvider(models=(), broken=True)

    with (
        patch("api.dependencies.ModelProviderFactory.get_provider", lambda *a, **k: provider),
        patch("api.routers.chat.create_hybrid_agent", lambda **k: _FakeAgent()),
    ):
        app.dependency_overrides[get_vector_store] = lambda: _FakeStore()
        try:
            response = _ask_chat()
        finally:
            app.dependency_overrides = {}

    assert provider.created == [], (
        f"the provider built {provider.created} from a model it refuses to serve"
    )
    assert response.status_code != 200, "the request answered from a refused model"
