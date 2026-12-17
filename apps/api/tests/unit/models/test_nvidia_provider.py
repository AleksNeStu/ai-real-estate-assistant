"""The NVIDIA NIM provider must name the models the endpoint serves **today**.

NVIDIA's catalogue turns over weekly, and the Nemotron line carries a trap
the model list has to survive: the reasoning trace and the visible answer
share one ``max_tokens`` budget. A provider that lists a model the endpoint
refuses builds nothing, and one that leaves the trace switched on spends the
whole budget before it answers.

The list was measured against the vendor's own model pages on 2026-12-11.
"""

from __future__ import annotations

import pytest

from models.providers.nvidia import DEFAULT_MODEL, NvidiaProvider


def _ids(provider: NvidiaProvider) -> list[str]:
    return [model.id for model in provider.list_models()]


def test_the_default_model_is_one_the_endpoint_serves():
    provider = NvidiaProvider()
    assert DEFAULT_MODEL in _ids(provider)


def test_the_deprecated_models_are_gone():
    """A model the endpoint refuses must not be offered any more.

    NVIDIA marks a retired endpoint as deprecated; it still answers a request
    with an error rather than with a model.
    """
    provider = NvidiaProvider()
    assert "meta/llama-3_3-70b-instruct" not in _ids(provider)


def test_the_deployment_can_add_models_without_a_code_change(monkeypatch):
    monkeypatch.setenv("NVIDIA_MODELS", "some/model-a, some/model-b")
    provider = NvidiaProvider()
    ids = _ids(provider)
    assert "some/model-a" in ids
    assert "some/model-b" in ids


def test_a_model_the_endpoint_does_not_serve_is_refused():
    """The refusal is the guard: the client is never built for a dead id."""
    provider = NvidiaProvider({"api_key": "nvapi-test"})
    with pytest.raises(ValueError):
        provider.create_model("meta/llama-3_3-70b-instruct")


def test_a_missing_key_gives_the_clear_error(monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    provider = NvidiaProvider()
    with pytest.raises(RuntimeError, match="NVIDIA_API_KEY"):
        provider.create_model(DEFAULT_MODEL)


def test_the_default_model_builds_a_client():
    provider = NvidiaProvider({"api_key": "nvapi-test"})
    llm = provider.create_model(DEFAULT_MODEL, max_tokens=64)
    assert getattr(llm, "model_name", None) == DEFAULT_MODEL


def test_the_reasoning_trace_is_switched_off_by_default():
    """The trace and the answer share one budget.

    With the trace on, a request whose budget is 4096 tokens can spend all of
    it on the trace and return no answer at all — so the provider asks the
    endpoint for the concise answer.
    """
    provider = NvidiaProvider({"api_key": "nvapi-test"})
    llm = provider.create_model(DEFAULT_MODEL, max_tokens=64)
    extra_body = getattr(llm, "extra_body", None) or {}
    assert extra_body["chat_template_kwargs"]["enable_thinking"] is False


def test_the_deployment_can_switch_the_trace_on(monkeypatch):
    monkeypatch.setenv("NVIDIA_ENABLE_THINKING", "true")
    provider = NvidiaProvider({"api_key": "nvapi-test"})
    llm = provider.create_model(DEFAULT_MODEL, max_tokens=64)
    extra_body = getattr(llm, "extra_body", None) or {}
    assert extra_body["chat_template_kwargs"]["enable_thinking"] is True
