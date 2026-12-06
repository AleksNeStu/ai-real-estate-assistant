"""The capabilities name the provider that actually answers, and the limits."""

from unittest.mock import patch

from api.routers import capabilities
from config.settings import get_settings


def test_the_open_deployment_reports_the_first_buildable_cascade_provider(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "demo_llm_mode", False, raising=False)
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
    monkeypatch.setattr(s, "demo_llm_mode", False, raising=False)
    monkeypatch.setattr(s, "demo_api_key_bypass", False, raising=False)
    monkeypatch.setattr(s, "default_provider", "minimax", raising=False)
    assert capabilities.build_capabilities(email_enabled=False)["llm"]["provider"] == "minimax"
