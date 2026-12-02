"""The Groq provider must name the models the API serves **today**.

The provider used to advertise ``llama-3.3-70b-versatile``,
``llama-3.1-8b-instant`` and ``gemma2-9b-it``. Groq retired all three, and
``create_model()`` refuses a model that is not in the list — so the free tier
picked a model the API answers with a 404, and the fallback that was supposed
to carry the demo carried nothing. The list was measured against the live API
on 2026-12-02.
"""

from __future__ import annotations

import pytest

from models.providers.groq import DEFAULT_MODEL, GroqProvider


def _ids(provider: GroqProvider) -> list[str]:
    return [model.id for model in provider.list_models()]


def test_the_default_model_is_one_the_api_serves():
    provider = GroqProvider()
    assert DEFAULT_MODEL in _ids(provider)


def test_the_retired_models_are_gone():
    """A model the API refuses must not be offered any more."""
    provider = GroqProvider()
    ids = _ids(provider)
    assert "llama-3.3-70b-versatile" not in ids
    assert "llama-3.1-8b-instant" not in ids
    assert "gemma2-9b-it" not in ids


def test_the_deployment_can_add_models_without_a_code_change(monkeypatch):
    monkeypatch.setenv("GROQ_MODELS", "some/model-a, some/model-b")
    provider = GroqProvider()
    ids = _ids(provider)
    assert "some/model-a" in ids
    assert "some/model-b" in ids


def test_a_model_the_api_does_not_serve_is_refused():
    """The refusal is the guard: the client is never built for a dead id."""
    provider = GroqProvider({"api_key": "gsk-test"})
    with pytest.raises(ValueError):
        provider.create_model("llama-3.3-70b-versatile")


def test_the_default_model_builds_a_client():
    provider = GroqProvider({"api_key": "gsk-test"})
    llm = provider.create_model(DEFAULT_MODEL, max_tokens=64)
    assert getattr(llm, "model_name", None) == DEFAULT_MODEL
