"""The test double is for the automated tests, and nothing else selects it.

A visitor cannot tell a prepared text from an answer. So the double follows its
own switch only: not the demo flags, not a spent budget, not a missing key.
"""

from __future__ import annotations

from core.test_double import TestDoubleLLM
from models.providers.google import GoogleProvider
from utils import free_tier


class TestTheDoubleAndTheCascade:
    def test_the_switch_of_the_tests_returns_the_double(self, monkeypatch):
        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings(llm_test_double=True))

        assert isinstance(free_tier.get_llm_for_free_user(), TestDoubleLLM)

    def test_the_double_never_builds_a_real_provider(self, monkeypatch):
        def _fail(name: str):
            def _boom():
                raise AssertionError(f"the double must not build the {name} provider")

            return _boom

        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings(llm_test_double=True))
        for name in free_tier._PROVIDERS_BY_NAME:
            monkeypatch.setitem(free_tier._PROVIDERS_BY_NAME, name, _fail(name))

        free_tier.get_llm_for_free_user()

    def test_the_reply_says_that_it_is_not_an_answer(self):
        assert "not an answer from a model" in TestDoubleLLM().invoke("What is 17 plus 25?").content

    def test_free_tier_disabled_returns_none(self, monkeypatch):
        monkeypatch.setattr(
            free_tier,
            "get_settings",
            lambda: _settings(free_tier_enabled=False),
        )

        assert free_tier.get_llm_for_free_user() is None

    def test_the_default_cascade_is_walked(self, monkeypatch):
        built: list[str] = []

        def _fake(name: str):
            def _build():
                built.append(name)
                return None

            return _build

        monkeypatch.setattr(free_tier, "get_settings", lambda: _settings())
        for name in free_tier._PROVIDERS_BY_NAME:
            monkeypatch.setitem(free_tier._PROVIDERS_BY_NAME, name, _fake(name))

        free_tier.get_llm_for_free_user()

        # The default cascade is walked; the opt-in providers (mistral,
        # deepseek) are reached only when the deployment names them.
        assert built == free_tier.DEFAULT_FREE_TIER_CASCADE
        # The free Gemini tier is not for visitors from the EEA.
        assert "google" not in built


class TestGoogleFallbackModel:
    """The Google fallback must name a model Google still serves."""

    def test_the_google_fallback_names_a_live_model(self, monkeypatch):
        """gemini-2.0-flash was retired on 2026-06-01.

        The provider does not check the id it is handed - it builds the client
        and lets the request fail with a 404 - so the cascade used to pick a
        model that cannot answer, and the fallback that was supposed to carry
        the free tier carried nothing.
        """
        built: list[str] = []

        class _Provider:
            def create_model(self, model_id: str, **_kwargs):
                built.append(model_id)
                return object()

        class _Factory:
            @staticmethod
            def get_provider(name: str):
                assert name == "google"
                return _Provider()

        monkeypatch.setattr(free_tier, "get_settings", lambda: _google_settings())
        monkeypatch.setattr(
            "models.provider_factory.ModelProviderFactory.get_provider",
            staticmethod(_Factory.get_provider),
        )

        free_tier._try_create_google_flash()

        assert built, "the google fallback built no model"
        live = {model.id for model in GoogleProvider().list_models()}
        assert built[0] in live, (
            f"{built[0]} is not a model the provider lists any more - "
            "the fallback must name one Google still serves"
        )


class _GoogleSettings:
    """A deployment with a Google key."""

    google_api_key = "test-key"  # pragma: allowlist secret - a stub, not a credential
    llm_test_double = False
    free_tier_enabled = True
    free_tier_provider_cascade: list[str] = []


def _google_settings() -> _GoogleSettings:
    return _GoogleSettings()


class _Settings:
    def __init__(self, llm_test_double: bool, free_tier_enabled: bool) -> None:
        self.llm_test_double = llm_test_double
        self.free_tier_enabled = free_tier_enabled
        self.free_tier_provider_cascade: list[str] = []


def _settings(llm_test_double: bool = False, free_tier_enabled: bool = True) -> _Settings:
    return _Settings(llm_test_double=llm_test_double, free_tier_enabled=free_tier_enabled)
