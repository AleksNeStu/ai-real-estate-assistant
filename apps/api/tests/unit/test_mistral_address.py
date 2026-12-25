"""Where requests to Mistral go. A regional address is a promise about the place of processing."""

import pytest

from models.providers.mistral import MistralProvider


def _address(monkeypatch: pytest.MonkeyPatch, value: str | None) -> str:
    monkeypatch.setenv("MISTRAL_API_KEY", "test")  # pragma: allowlist secret
    if value is None:
        monkeypatch.delenv("MISTRAL_BASE_URL", raising=False)
    else:
        monkeypatch.setenv("MISTRAL_BASE_URL", value)
    model = MistralProvider().create_model("mistral-small-latest")
    return str(model.openai_api_base)  # type: ignore[attr-defined]


@pytest.mark.parametrize("value", [None, ""])
def test_the_global_address_is_the_default(
    monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    assert _address(monkeypatch, value) == "https://api.mistral.ai/v1"


def test_a_regional_address_is_the_one_the_model_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    regional = "https://api.eu.mistral.ai/v1"

    assert _address(monkeypatch, regional) == regional
