"""The capabilities name the provider that actually answers, and the limits."""

from unittest.mock import patch

from api.routers import capabilities
from config.settings import get_settings


def test_the_open_deployment_reports_the_first_buildable_cascade_provider(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "llm_test_double", False)
    monkeypatch.setattr(s, "demo_api_key_bypass", True, raising=False)
    monkeypatch.setattr(s, "free_tier_enabled", True, raising=False)
    monkeypatch.setattr(s, "free_tier_provider_cascade", ["minimax", "groq"], raising=False)
    monkeypatch.setattr(s, "default_provider", "openai", raising=False)
    with patch(
        "utils.free_tier._build_provider", side_effect=lambda n: object() if n == "groq" else None
    ):
        caps = capabilities.build_capabilities(email_enabled=False)
    assert caps["llm"]["provider"] == "groq"
    assert caps["llm"]["default_provider"] == "openai"
    assert caps["access"]["demo_api_key_bypass"] is True
    assert caps["free_tier"]["enabled"] is True
    assert {"enabled", "requests_per_minute", "forms_per_minute"} <= set(caps["rate_limits"])
    assert "internet_enabled" in caps and "valuation_mode" in caps


def test_a_private_deployment_reports_its_default(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "llm_test_double", False)
    monkeypatch.setattr(s, "demo_api_key_bypass", False, raising=False)
    monkeypatch.setattr(s, "default_provider", "minimax", raising=False)
    monkeypatch.setattr(
        "models.provider_factory.resolve_api_key", lambda name: "k" if name == "minimax" else None
    )
    llm = capabilities.build_capabilities(email_enabled=False)["llm"]
    assert (llm["mode"], llm["provider"]) == ("provider", "minimax")


def test_a_deployment_without_a_key_says_that_it_has_no_model(monkeypatch):
    """The interface asks for a key instead of taking a question it cannot answer."""
    s = get_settings()
    monkeypatch.setattr(s, "llm_test_double", False)
    monkeypatch.setattr(s, "demo_api_key_bypass", False, raising=False)
    monkeypatch.setattr("models.provider_factory.resolve_api_key", lambda _name: None)
    monkeypatch.setattr("utils.free_tier._build_provider", lambda _name: None)

    llm = capabilities.build_capabilities(email_enabled=False)["llm"]

    assert (llm["mode"], llm["provider"]) == ("none", "")
    offered = {item["id"] for item in llm["own_key_providers"]}
    assert {"openai", "minimax", "mistral"} <= offered
    assert not offered & {"ollama", "local"}, "a local runtime is not reached with a key"


def test_any_key_configures_the_assistant(monkeypatch):
    """DEFAULT_PROVIDER names one provider and the key belongs to another."""
    s = get_settings()
    monkeypatch.setattr(s, "llm_test_double", False)
    monkeypatch.setattr(s, "demo_api_key_bypass", False, raising=False)
    monkeypatch.setattr(s, "default_provider", "minimax", raising=False)
    monkeypatch.setattr(
        "models.provider_factory.resolve_api_key", lambda name: "k" if name == "openai" else None
    )
    monkeypatch.setattr("utils.free_tier._build_provider", lambda _name: None)

    llm = capabilities.build_capabilities(email_enabled=False)["llm"]

    assert (llm["mode"], llm["provider"]) == ("provider", "openai")
