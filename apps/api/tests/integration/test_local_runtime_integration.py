"""A deployment that serves itself - the local runtime, end to end.

The generic local runtime is the one provider a deployment can answer with
without a key: LM Studio, llama.cpp, vLLM, LocalAI, Jan and the rest speak
the OpenAI dialect, and the product has to reach all of them. These tests
hold the three places that matter together:

- the free-tier cascade can build a client from the runtime the machine
  serves, and refuses to answer from a runtime that serves nothing;
- the readiness probe asks the runtime and answers with what it found,
  rather than crashing when the probe fails;
- the key validator knows the runtime carries no key, so it is not asked
  for one.

The runtime is faked here on purpose: what runs on the machine the tests
run on is not the tests' business.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from api.health import _local_runtime_available
from utils.api_key_validator import APIKeyValidator
from utils.free_tier import get_llm_for_free_user, reset_free_tier_provider_cache


def _runtime(models: list[str], answers: bool = True):
    """A local runtime that answers, and serves the models it is given."""
    runtime = MagicMock()
    runtime.display_name = "Local runtime (OpenAI-compatible)"
    runtime.validate_connection.return_value = (answers, None)
    runtime.list_available_models.return_value = models
    runtime.create_model.return_value = MagicMock()
    return runtime


def _settings(cascade: list[str]):
    """The settings of a deployment whose free tier is the local runtime."""
    return SimpleNamespace(
        demo_llm_mode=False,
        free_tier_enabled=True,
        free_tier_provider_cascade=cascade,
    )


class TestTheCascadeOnALocalRuntime:
    """The free tier answers from the runtime the machine serves."""

    def test_the_cascade_answers_from_the_runtime(self):
        reset_free_tier_provider_cache()
        runtime = _runtime(["qwen3:8b"])

        with (
            patch("utils.free_tier.get_settings", return_value=_settings(["local"])),
            patch(
                "models.provider_factory.ModelProviderFactory.get_provider", return_value=runtime
            ),
        ):
            model = get_llm_for_free_user("local")

        assert model is not None
        runtime.create_model.assert_called_once()
        assert runtime.create_model.call_args.kwargs["model_id"] == "qwen3:8b"

    def test_a_runtime_that_serves_nothing_cannot_answer(self):
        """A runtime with no models is not a runtime the cascade can use."""
        reset_free_tier_provider_cache()
        runtime = _runtime([])

        with (
            patch("utils.free_tier.get_settings", return_value=_settings(["local"])),
            patch(
                "models.provider_factory.ModelProviderFactory.get_provider", return_value=runtime
            ),
        ):
            model = get_llm_for_free_user("local")

        assert model is None

    def test_a_runtime_that_does_not_answer_cannot_answer(self):
        reset_free_tier_provider_cache()
        runtime = _runtime(["qwen3:8b"], answers=False)

        with (
            patch("utils.free_tier.get_settings", return_value=_settings(["local"])),
            patch(
                "models.provider_factory.ModelProviderFactory.get_provider", return_value=runtime
            ),
        ):
            model = get_llm_for_free_user("local")

        assert model is None


class TestTheReadinessProbe:
    """What the health check answers about the runtime."""

    def test_a_runtime_that_answers_is_reported(self):
        with patch(
            "models.provider_factory.ModelProviderFactory.get_provider",
            return_value=_runtime(["qwen3:8b"]),
        ):
            assert _local_runtime_available() is True

    def test_a_probe_that_fails_is_answered_not_crashed(self):
        """The probe's failure is the answer: there is no runtime here."""
        with patch(
            "models.provider_factory.ModelProviderFactory.get_provider",
            side_effect=RuntimeError("the runtime is not there"),
        ):
            assert _local_runtime_available() is False


class TestTheKeyValidator:
    """The runtime carries no key, so none is asked for."""

    def test_the_local_runtime_is_not_asked_for_a_key(self):
        generic = APIKeyValidator.generic_providers()
        assert "local" not in generic
        assert "ollama" not in generic
        # A provider that speaks the OpenAI protocol is still checked - the
        # local runtimes are the ones that carry no key.
        assert "openrouter" in generic


@pytest.fixture(autouse=True)
def _a_clean_cache():
    """The built clients are remembered between tests; they must not leak."""
    reset_free_tier_provider_cache()
    yield
    reset_free_tier_provider_cache()
