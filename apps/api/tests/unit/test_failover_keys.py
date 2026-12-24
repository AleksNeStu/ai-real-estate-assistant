"""Every provider with a key takes part in the failover, and Ollama is found where it is."""

import pytest

from api import health
from config.settings import AppSettings
from models.provider_factory import _PROVIDER_MODULES
from models.providers.ollama import ollama_address

# They run on the reader's machine and have no key.
WITHOUT_A_KEY = {"ollama", "local"}
FIELDS = {"zai": "zhipuai_api_key"}


def _settings(**keys: str) -> AppSettings:
    empty = {
        FIELDS.get(name, f"{name}_api_key"): None
        for name in _PROVIDER_MODULES.keys() - WITHOUT_A_KEY
    }
    return AppSettings(**{**empty, **keys})


@pytest.fixture(autouse=True)
def no_lists(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("OPENAI", "ANTHROPIC", "GOOGLE", "XAI", "DEEPSEEK", "ZHIPUAI", "MOONSHOT"):
        monkeypatch.delenv(f"{name}_API_KEYS", raising=False)
    for name in ("GROQ", "MISTRAL", "DASHSCOPE"):
        monkeypatch.delenv(f"{name}_API_KEYS", raising=False)


@pytest.mark.parametrize("provider", sorted(_PROVIDER_MODULES.keys() - WITHOUT_A_KEY))
def test_a_single_key_is_tried(provider: str) -> None:
    """Groq, Mistral, Qwen, Together, Fireworks, Hugging Face and NVIDIA were left out."""
    settings = _settings(**{FIELDS.get(provider, f"{provider}_api_key"): "k"})

    assert settings.provider_api_keys == {provider: ["k"]}


def test_a_list_for_one_provider_does_not_take_the_others_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEYS", "a, b")

    settings = _settings(openai_api_key="c", groq_api_key="k")

    assert settings.provider_api_keys == {"openai": ["a", "b"], "groq": ["k"]}


async def test_the_readiness_check_asks_ollama_where_the_example_puts_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.setenv("OLLAMA_API_BASE", "http://ollama:11434")
    asked: list[str] = []

    class _Client:
        def __init__(self, **_: object) -> None: ...

        async def __aenter__(self) -> "_Client":
            return self

        async def __aexit__(self, *_: object) -> None: ...

        async def get(self, url: str) -> None:
            asked.append(url)
            raise OSError("nobody there")

    monkeypatch.setattr("httpx.AsyncClient", _Client)
    monkeypatch.setattr(health, "_local_runtime_available", lambda: False)

    await health.check_llm_provider()

    assert ollama_address() == "http://ollama:11434"
    assert asked == ["http://ollama:11434/api/tags"]
