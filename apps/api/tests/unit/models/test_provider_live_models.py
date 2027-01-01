"""What the providers serve right now, and what the catalogue says.

The catalogue is a claim about a provider's models and it goes stale: a
provider retires a model or ships a new one, and the catalogue keeps naming
the old ones. These tests hold the two answers against each other - the
comparison that tells an operator which models are gone and which are new -
and hold the layer that reads a provider's own list.
"""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from models.providers.live import (
    LiveModelUnavailable,
    _ids_from_payload,
    anthropic_models,
    discover_openai_compatible_endpoint,
    google_models,
    openai_compatible_models,
)
from services.provider_status_service import compare, live_models


class TestCompare:
    """The catalogue against the provider's own answer."""

    def test_a_model_the_provider_serves_is_not_gone(self):
        gone, new = compare(["gpt-4o", "gpt-4o-mini"], ["gpt-4o", "gpt-4o-mini"])
        assert gone == []
        assert new == []

    def test_a_retired_model_is_gone(self):
        gone, new = compare(["gpt-4o", "gpt-4-turbo"], ["gpt-4o"])
        assert gone == ["gpt-4-turbo"]
        assert new == []

    def test_a_dated_variant_is_the_same_model(self):
        """A provider often serves a dated variant of the catalogue's id."""
        gone, new = compare(["gpt-4o"], ["gpt-4o-2024-08-06"])
        assert gone == []
        assert new == []

    def test_a_word_is_another_model(self):
        """Only a version stamp counts as a variant - a word does not."""
        gone, new = compare(["gpt-4o"], ["gpt-4o-mini"])
        assert gone == ["gpt-4o"]
        assert new == ["gpt-4o-mini"]

    def test_a_model_the_catalogue_does_not_name_is_new(self):
        gone, new = compare(["gpt-4o"], ["gpt-4o", "gpt-5.6-luna"])
        assert gone == []
        assert new == ["gpt-5.6-luna"]

    def test_an_empty_catalogue_makes_everything_new(self):
        gone, new = compare([], ["gpt-4o"])
        assert gone == []
        assert new == ["gpt-4o"]


class TestLiveModels:
    """One provider, asked for the models it serves right now."""

    def test_a_provider_that_answers_is_reachable(self):
        provider = MagicMock()
        provider.display_name = "OpenAI"
        provider.list_available_models.return_value = ["gpt-4o", "gpt-5.6-luna"]

        with (
            patch(
                "services.provider_status_service.ModelProviderFactory.get_provider",
                return_value=provider,
            ),
            patch("services.provider_status_service._catalogue_ids", return_value=["gpt-4o"]),
        ):
            state = live_models("openai")

        assert state.reachable is True
        assert state.source == "provider-api"
        assert state.models == ["gpt-4o", "gpt-5.6-luna"]
        assert state.gone == []
        assert state.new == ["gpt-5.6-luna"]
        assert state.error is None

    def test_a_provider_that_cannot_be_asked_says_so(self):
        """An empty list would read like the provider serves nothing."""
        provider = MagicMock()
        provider.display_name = "OpenAI"
        provider.list_available_models.return_value = None

        with patch(
            "services.provider_status_service.ModelProviderFactory.get_provider",
            return_value=provider,
        ):
            state = live_models("openai")

        assert state.reachable is False
        assert state.models == []
        assert state.error

    def test_a_provider_that_refuses_reports_the_reason(self):
        provider = MagicMock()
        provider.display_name = "OpenAI"
        provider.list_available_models.side_effect = LiveModelUnavailable(
            "the provider answered HTTP 401"
        )

        with patch(
            "services.provider_status_service.ModelProviderFactory.get_provider",
            return_value=provider,
        ):
            state = live_models("openai")

        assert state.reachable is False
        assert "401" in state.error

    def test_an_unknown_provider_is_reported_not_raised(self):
        with patch(
            "services.provider_status_service.ModelProviderFactory.get_provider",
            side_effect=ValueError("Unknown provider 'nope'"),
        ):
            state = live_models("nope")

        assert state.reachable is False
        assert state.error


class TestTheOpenAICompatibleListing:
    """The listing in the shape the OpenAI protocol answers."""

    def test_the_data_shape_is_read(self):
        with patch("httpx.get") as get:
            get.return_value = MagicMock(status_code=200, json=lambda: {"data": [{"id": "gpt-4o"}]})
            assert openai_compatible_models("https://api.example/v1", "key") == ["gpt-4o"]

    def test_a_base_without_the_version_segment_is_tried_both_ways(self):
        with patch("httpx.get") as get:
            get.side_effect = [
                MagicMock(status_code=404),
                MagicMock(status_code=200, json=lambda: {"data": [{"id": "gpt-4o"}]}),
            ]
            assert openai_compatible_models("https://api.example", "key") == ["gpt-4o"]
        assert get.call_args_list[0].args[0].endswith("/models")
        assert get.call_args_list[1].args[0].endswith("/v1/models")

    def test_a_provider_that_refuses_raises(self):
        with patch("httpx.get") as get:
            get.return_value = MagicMock(status_code=401)
            with pytest.raises(LiveModelUnavailable):
                openai_compatible_models("https://api.example/v1", "bad-key")

    def test_the_key_travels_in_the_header_and_nowhere_else(self):
        with patch("httpx.get") as get:
            get.return_value = MagicMock(status_code=200, json=lambda: {"data": [{"id": "gpt-4o"}]})
            openai_compatible_models("https://api.example/v1", "secret-key")
        _, kwargs = get.call_args
        assert kwargs["headers"]["Authorization"] == "Bearer secret-key"
        assert "secret-key" not in str(kwargs.get("params"))


class TestTheGoogleListing:
    """Google names its models with a prefix the product does not carry."""

    def test_the_prefix_is_stripped(self):
        with patch("httpx.get") as get:
            get.return_value = MagicMock(
                status_code=200,
                json=lambda: {"models": [{"name": "models/gemini-3.8-flash"}]},
            )
            assert google_models("https://genai.example/v1beta", "key") == ["gemini-3.8-flash"]


class TestTheAnthropicListing:
    """Anthropic speaks its own protocol."""

    def test_the_models_are_read(self):
        with patch("httpx.get") as get:
            get.return_value = MagicMock(
                status_code=200, json=lambda: {"data": [{"id": "claude-opus-5-5"}]}
            )
            assert anthropic_models("https://api.anthropic.com/v1", "key") == ["claude-opus-5-5"]

    def test_the_key_and_the_version_travel_together(self):
        with patch("httpx.get") as get:
            get.return_value = MagicMock(status_code=200, json=lambda: {"data": []})
            anthropic_models("https://api.anthropic.com/v1", "key")
        _, kwargs = get.call_args
        assert kwargs["headers"]["x-api-key"] == "key"
        assert kwargs["headers"]["anthropic-version"] == "2023-06-01"

    def test_a_base_without_the_version_segment_gets_it(self):
        with patch("httpx.get") as get:
            get.return_value = MagicMock(status_code=200, json=lambda: {"data": []})
            anthropic_models("https://api.anthropic.com", "key")
        assert get.call_args.args[0] == "https://api.anthropic.com/v1/models"


class TestTheShapeOfAnAnswer:
    """A provider's list arrives in more shapes than one."""

    def test_an_answer_that_is_not_an_object_has_no_ids(self):
        assert _ids_from_payload(["gpt-4o"]) == []

    def test_a_bare_string_is_an_id(self):
        assert _ids_from_payload({"data": ["gpt-4o"]}) == ["gpt-4o"]

    def test_an_entry_that_is_neither_a_string_nor_an_object_is_skipped(self):
        assert _ids_from_payload({"data": [42, {"id": "gpt-4o"}]}) == ["gpt-4o"]

    def test_an_entry_without_an_id_is_skipped(self):
        assert _ids_from_payload({"data": [{"name": ""}, {"id": "gpt-4o"}]}) == ["gpt-4o"]


class TestWhenTheProviderDoesNotAnswer:
    """A failure is reported, never guessed around."""

    def test_a_transport_failure_is_one_fact(self):
        with patch("httpx.get", side_effect=httpx.ConnectError("no route to host")):
            with pytest.raises(LiveModelUnavailable) as raised:
                openai_compatible_models("https://api.example/v1", "key")
        assert "did not answer" in str(raised.value)

    def test_a_body_that_is_not_json_is_a_failure(self):
        response = MagicMock(status_code=200)
        response.json.side_effect = ValueError("not json at all")
        with patch("httpx.get", return_value=response):
            with pytest.raises(LiveModelUnavailable) as raised:
                openai_compatible_models("https://api.example/v1", "key")
        assert "not JSON" in str(raised.value)


class TestDiscovery:
    """Which local runtime is on this machine."""

    def test_the_first_candidate_that_answers_wins(self):
        def answer(url, **kwargs):
            if "1234" in url:
                return MagicMock(status_code=200)
            return MagicMock(status_code=404)

        with patch("httpx.get", side_effect=answer):
            found = discover_openai_compatible_endpoint(
                [("http://localhost:1234", "/v1"), ("http://localhost:8000", "/v1")],
                timeout=0.1,
            )
        assert found == "http://localhost:1234/v1"

    def test_no_candidate_answers_is_no_endpoint(self):
        with patch("httpx.get", return_value=MagicMock(status_code=404)):
            assert (
                discover_openai_compatible_endpoint([("http://localhost:1234", "/v1")], timeout=0.1)
                is None
            )

    def test_a_runtime_that_is_not_there_is_not_a_failure(self):
        """A runtime that is not running must not raise - it is simply absent."""
        with patch("httpx.get", side_effect=OSError("connection refused")):
            assert (
                discover_openai_compatible_endpoint([("http://localhost:1234", "/v1")], timeout=0.1)
                is None
            )

    def test_an_empty_candidate_list_is_no_endpoint(self):
        assert discover_openai_compatible_endpoint([]) is None


class TestTheProviderOwnListing:
    """Each provider is asked at its own endpoint, in its own protocol.

    A provider that cannot be asked has no list - and says so, rather than
    answering with an empty one that reads like "it serves nothing".
    """

    def test_anthropic_is_asked_with_its_own_protocol(self):
        from models.providers.anthropic import AnthropicProvider

        provider = AnthropicProvider()
        with patch(
            "models.providers.anthropic.anthropic_models", return_value=["claude-opus-5-5"]
        ) as listing:
            models = provider.list_available_models()

        assert models == ["claude-opus-5-5"]
        assert listing.call_args.args[0] == provider.base_url

    def test_an_anthropic_model_is_built_and_only_an_old_one_gets_a_temperature(self):
        from models.providers.anthropic import AnthropicProvider

        provider = AnthropicProvider(config={"api_key": "test-key"})
        current = provider.create_model("claude-haiku-5-5")
        older = provider.create_model("claude-sonnet-4-5-20250929", temperature=0.0)

        assert (current.model, current.temperature) == ("claude-haiku-5-5", None)
        assert (older.model, older.temperature) == ("claude-sonnet-4-5-20250929", 0.0)

    def test_google_is_asked_with_its_own_protocol(self):
        from models.providers.google import GoogleProvider

        provider = GoogleProvider()
        with patch(
            "models.providers.google.google_models", return_value=["gemini-3.8-flash"]
        ) as listing:
            models = provider.list_available_models()

        assert models == ["gemini-3.8-flash"]
        assert listing.call_args.args[0] == provider.base_url

    def test_the_endpoint_is_the_providers_own(self):
        """There is no second copy of a provider's URL anywhere."""
        from models.providers.opencode import OpenCodeProvider

        assert OpenCodeProvider().base_url == "https://opencode.ai/zen/go/v1"

    def test_a_provider_that_names_no_endpoint_has_none(self):
        from models.providers.base import ModelProvider

        class _Bare(ModelProvider):
            @property
            def name(self) -> str:
                return "bare"

            @property
            def display_name(self) -> str:
                return "Bare"

            @property
            def requires_api_key(self) -> bool:
                return False

            def list_models(self):
                return []

            def create_model(
                self,
                model_id,
                temperature=0.0,
                max_tokens=None,
                streaming=True,
                **kwargs,
            ):
                raise NotImplementedError

        assert _Bare().base_url is None
        assert _Bare().list_available_models() is None

    def test_the_openai_compatible_provider_asks_its_own_endpoint(self):
        from models.providers.deepseek import DeepSeekProvider

        with patch(
            "models.providers.base.openai_compatible_models", return_value=["deepseek-chat"]
        ) as listing:
            models = DeepSeekProvider().list_available_models()

        assert models == ["deepseek-chat"]
        assert listing.call_args.args[0] == "https://api.deepseek.com"
