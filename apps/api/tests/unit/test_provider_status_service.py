"""Which providers this deployment carries a key for, and what they serve.

The catalogue says what a provider *could* serve; the provider itself says
what it serves right now. These tests hold the two layers together - the
registry that says which providers exist, the settings that say which of them
are configured here, and the answers that come back from a provider that is
asked.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from services.provider_status_service import (
    _catalogue_ids,
    configured_providers,
    live_models,
    live_models_async,
    live_models_for,
)


def _provider(models=None, display_name="OpenAI"):
    """A provider that answers the way a real one does."""
    provider = MagicMock()
    provider.display_name = display_name
    provider.list_available_models.return_value = models
    provider.list_models.return_value = [SimpleNamespace(id=model) for model in (models or [])]
    return provider


class TestTheConfiguredProviders:
    """A provider is configured when this deployment holds its key."""

    def test_a_provider_with_a_key_is_configured(self):
        settings = SimpleNamespace(openai_api_key="sk-test", anthropic_api_key="")
        assert configured_providers(settings) == ["openai"]

    def test_a_deployment_with_no_keys_configures_nobody(self):
        assert configured_providers(SimpleNamespace()) == []

    def test_a_provider_with_no_key_to_hold_is_not_reported(self):
        """Ollama is local: it carries no key, so the probe is what finds it."""
        settings = SimpleNamespace(openai_api_key="sk-test")
        configured = configured_providers(settings)
        assert configured == ["openai"]
        assert "ollama" not in configured


class TestTheCatalogueOfAProvider:
    """The model ids the catalogue names for one provider."""

    def test_the_ids_are_read(self):
        provider = _provider(["gpt-4o", "gpt-4o-mini"])
        with patch(
            "services.provider_status_service.ModelProviderFactory.get_provider",
            return_value=provider,
        ):
            assert _catalogue_ids("openai") == ["gpt-4o", "gpt-4o-mini"]

    def test_a_provider_that_cannot_be_built_has_no_catalogue(self):
        with patch(
            "services.provider_status_service.ModelProviderFactory.get_provider",
            side_effect=ValueError("the provider module is broken"),
        ):
            assert _catalogue_ids("nope") == []


class TestAFailureThatIsNotTheProvidersOwn:
    """A failure that is not a refusal is still reported, not raised."""

    def test_a_provider_that_fails_oddly_is_reported(self):
        provider = _provider()
        provider.list_available_models.side_effect = RuntimeError("the socket closed")

        with patch(
            "services.provider_status_service.ModelProviderFactory.get_provider",
            return_value=provider,
        ):
            state = live_models("openai")

        assert state.reachable is False
        assert "the socket closed" in state.error


class TestAskingProviders:
    """One provider, and several, asked off the event loop."""

    @pytest.mark.asyncio
    async def test_one_provider_is_asked(self):
        provider = _provider(["gpt-4o"])
        with (
            patch(
                "services.provider_status_service.ModelProviderFactory.get_provider",
                return_value=provider,
            ),
            patch("services.provider_status_service._catalogue_ids", return_value=["gpt-4o"]),
        ):
            state = await live_models_async("openai")

        assert state.provider == "openai"
        assert state.reachable is True
        assert state.models == ["gpt-4o"]

    @pytest.mark.asyncio
    async def test_several_providers_are_asked(self):
        provider = _provider(["gpt-4o"], display_name="OpenAI")
        with (
            patch(
                "services.provider_status_service.ModelProviderFactory.get_provider",
                return_value=provider,
            ),
            patch("services.provider_status_service._catalogue_ids", return_value=[]),
        ):
            states = await live_models_for(["openai", "anthropic"])

        assert [state.provider for state in states] == ["openai", "anthropic"]

    @pytest.mark.asyncio
    async def test_no_provider_is_no_answer(self):
        assert await live_models_for([]) == []
