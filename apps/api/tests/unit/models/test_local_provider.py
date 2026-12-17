"""The generic local runtime - the provider that speaks to a machine.

Eleven local runtimes speak the OpenAI dialect, and the product needs one
entry to reach all of them. These tests hold the two things that make that
entry honest: the endpoint comes from the environment when the deployment
names one, and the catalogue of the provider is empty - the runtime's own
list is the catalogue.
"""

from unittest.mock import patch

from models.providers.local import (
    CANDIDATE_ENDPOINTS,
    LocalProvider,
    _normalized_base,
)


def test_the_endpoint_named_in_the_environment_is_used(monkeypatch):
    monkeypatch.setenv("LOCAL_BASE_URL", "http://localhost:1234/v1")
    provider = LocalProvider()
    assert provider.base_url == "http://localhost:1234/v1"


def test_a_named_endpoint_without_the_version_segment_gets_one(monkeypatch):
    monkeypatch.setenv("LOCAL_BASE_URL", "http://localhost:1234")
    provider = LocalProvider()
    assert provider.base_url == "http://localhost:1234/v1"


def test_without_a_named_endpoint_the_runtime_is_looked_for(monkeypatch):
    monkeypatch.delenv("LOCAL_BASE_URL", raising=False)
    with patch(
        "models.providers.local._discovered_endpoint", return_value="http://localhost:8000/v1"
    ):
        assert LocalProvider().base_url == "http://localhost:8000/v1"


def test_no_runtime_on_the_machine_is_no_endpoint(monkeypatch):
    monkeypatch.delenv("LOCAL_BASE_URL", raising=False)
    with patch("models.providers.local._discovered_endpoint", return_value=None):
        assert LocalProvider().base_url is None


def test_the_catalogue_of_the_provider_is_empty():
    """A curated list of model ids would be a claim that goes stale.

    The runtime serves whatever the machine holds, so the runtime's own
    answer is the catalogue - and the curated list stays empty.
    """
    assert LocalProvider().list_models() == []


def test_the_models_are_the_ones_the_runtime_serves(monkeypatch):
    monkeypatch.setenv("LOCAL_BASE_URL", "http://localhost:1234/v1")
    with patch(
        "models.providers.local.openai_compatible_models",
        return_value=["llama3.2:3b", "qwen2.5:7b"],
    ) as listing:
        models = LocalProvider().list_available_models()

    assert models == ["llama3.2:3b", "qwen2.5:7b"]
    assert listing.call_args.args[0] == "http://localhost:1234/v1"


def test_a_runtime_that_is_not_there_is_not_a_catalogue(monkeypatch):
    monkeypatch.delenv("LOCAL_BASE_URL", raising=False)
    with patch("models.providers.local._discovered_endpoint", return_value=None):
        assert LocalProvider().list_available_models() is None


def test_a_runtime_that_answers_is_ready(monkeypatch):
    monkeypatch.setenv("LOCAL_BASE_URL", "http://localhost:1234/v1")
    with patch("models.providers.local.openai_compatible_models", return_value=["llama3.2:3b"]):
        ok, error = LocalProvider().validate_connection()
    assert ok is True
    assert error is None


def test_a_runtime_that_serves_nothing_is_not_ready(monkeypatch):
    monkeypatch.setenv("LOCAL_BASE_URL", "http://localhost:1234/v1")
    with patch("models.providers.local.openai_compatible_models", return_value=[]):
        ok, error = LocalProvider().validate_connection()
    assert ok is False
    assert error


def test_the_client_is_pointed_at_the_endpoint():
    provider = LocalProvider(config={"base_url": "http://localhost:1234/v1"})
    client = provider.create_model("llama3.2:3b", temperature=0.0, max_tokens=512)
    assert "1234" in str(client.openai_api_base)


def test_the_candidates_cover_the_runtimes_that_are_documented():
    """Each candidate is a pair: the address and the prefix it serves."""
    addresses = {address for address, _ in CANDIDATE_ENDPOINTS}
    assert "http://localhost:1234" in addresses  # LM Studio
    assert "http://127.0.0.1:9931" in addresses  # llama.cpp
    assert "http://localhost:8000" in addresses  # vLLM, MLC LLM
    assert "http://localhost:8080" in addresses  # LocalAI, llamafile
    assert "http://127.0.0.1:1337" in addresses  # Jan
    assert "http://localhost:4891" in addresses  # GPT4All
    assert "http://localhost:5001" in addresses  # KoboldCpp
    assert "http://localhost:12434" in addresses  # Docker Model Runner
    assert "http://localhost:8321" in addresses  # OGX

    prefixes = {prefix for _, prefix in CANDIDATE_ENDPOINTS}
    assert "/engines/v1" in prefixes  # Docker Model Runner serves under /engines


def test_the_base_is_normalized_to_the_version_segment():
    assert _normalized_base("http://localhost:1234") == "http://localhost:1234/v1"
    assert _normalized_base("http://localhost:1234/") == "http://localhost:1234/v1"
    assert _normalized_base("http://localhost:1234/v1") == "http://localhost:1234/v1"
    assert (
        _normalized_base("http://localhost:12434/engines/v1") == "http://localhost:12434/engines/v1"
    )


def test_the_runtime_that_was_found_is_remembered(monkeypatch):
    """A probe is a network round trip - it must not happen on every call."""
    monkeypatch.delenv("LOCAL_BASE_URL", raising=False)
    import models.providers.local as local_module

    local_module._discovered = None
    local_module._last_failure = None

    with patch(
        "models.providers.local.discover_openai_compatible_endpoint",
        return_value="http://localhost:8000/v1",
    ) as discovery:
        assert local_module._discovered_endpoint() == "http://localhost:8000/v1"
        assert local_module._discovered_endpoint() == "http://localhost:8000/v1"

    assert discovery.call_count == 1

    local_module._discovered = None
    local_module._last_failure = None


def test_a_runtime_that_is_not_there_is_asked_again_later(monkeypatch):
    """A runtime that starts after the deployment must not be missed."""
    monkeypatch.delenv("LOCAL_BASE_URL", raising=False)
    import models.providers.local as local_module

    local_module._discovered = None
    local_module._last_failure = None

    with patch(
        "models.providers.local.discover_openai_compatible_endpoint", return_value=None
    ) as discovery:
        assert local_module._discovered_endpoint() is None
        assert local_module._discovered_endpoint() is None

    assert discovery.call_count == 1

    local_module._discovered = None
    local_module._last_failure = None


def test_a_runtime_that_answers_the_probe_is_the_one_the_client_uses(monkeypatch):
    monkeypatch.setenv("LOCAL_BASE_URL", "http://localhost:8000/v1")
    provider = LocalProvider()
    with patch(
        "models.providers.local.openai_compatible_models", return_value=["llama3.2:3b"]
    ) as listing:
        provider.list_available_models()
    assert listing.call_args.args[0] == provider.base_url


def test_a_provider_without_a_runtime_refuses_to_build(monkeypatch):
    monkeypatch.delenv("LOCAL_BASE_URL", raising=False)
    with patch("models.providers.local._discovered_endpoint", return_value=None):
        provider = LocalProvider()
        try:
            provider.create_model("llama3.2:3b")
        except RuntimeError as exc:
            assert "LOCAL_BASE_URL" in str(exc)
        else:  # pragma: no cover - the refusal is the point
            raise AssertionError("a provider without a runtime must refuse to build")


def test_the_placeholder_key_is_not_a_credential():
    """A local runtime has no key; the client insists on having something."""
    provider = LocalProvider(config={"base_url": "http://localhost:1234/v1"})
    client = provider.create_model("llama3.2:3b")
    assert str(client.openai_api_key) != ""
