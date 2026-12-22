"""A visitor's own provider key.

A visitor may answer with their own account instead of the deployment's: the
browser sends the key with each question and keeps it for the tab only. The
server uses it for that request and holds it nowhere - not in a cache, not in
the database, not in a log.

The provider is chosen from the hosted ones. A local runtime is left out: its
address belongs to the deployment, and a visitor has no key for it.
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from langchain_core.language_models import BaseChatModel
from starlette.requests import Request

from config.settings import get_settings
from utils.model_errors import OwnKeyInvalid

KEY_HEADER = "x-model-key"
PROVIDER_HEADER = "x-model-provider"

# Printable, no spaces: what every provider's key looks like, and nothing that
# could break out of a header.
_KEY = re.compile(r"^[\x21-\x7e]{8,512}$")


@dataclass(frozen=True)
class OwnKey:
    provider: str
    # Never in a repr: a dataclass prints its fields into tracebacks and logs.
    key: str = field(repr=False)


def _provider_class(name: str) -> Any:
    from models.provider_factory import _load_provider_class

    return _load_provider_class(name)


@functools.lru_cache(maxsize=1)
def _hosted_providers() -> tuple[tuple[str, str], ...]:
    """Every provider that is reached with a key: (id, name), by name."""
    from models.provider_factory import ModelProviderFactory

    offered: list[tuple[str, str]] = []
    for name in ModelProviderFactory.list_providers():
        # Built without a key on purpose: this reads the name and what the
        # provider needs, and must not pick up the deployment's own key.
        provider = _provider_class(name)(config={"api_key": ""})
        if provider.is_local or not provider.requires_api_key:
            continue
        offered.append((name, provider.display_name))
    return tuple(sorted(offered, key=lambda item: item[1].lower()))


def own_key_providers() -> list[dict[str, str]]:
    """The providers a visitor can bring a key for: id and name."""
    if not get_settings().own_model_keys_enabled:
        return []
    return [{"id": name, "label": label} for name, label in _hosted_providers()]


def own_key_of(request: Optional[Request]) -> Optional[OwnKey]:
    """The key this request carries, or None when it carries none.

    A half-filled pair is an error and not "no key": the visitor meant to pay
    for the answer themselves, and must not spend the deployment's budget by
    a typo.
    """
    if request is None:
        return None
    key = (request.headers.get(KEY_HEADER) or "").strip()
    provider = (request.headers.get(PROVIDER_HEADER) or "").strip().lower()
    if not key and not provider:
        return None
    offered = {item["id"] for item in own_key_providers()}
    if provider not in offered or not _KEY.match(key):
        raise OwnKeyInvalid()
    return OwnKey(provider=provider, key=key)


def _default_model_id(provider_name: str, provider: Any) -> str:
    """The model the application answers with on this provider."""
    settings = get_settings()
    chosen = {
        "minimax": settings.minimax_default_model,
        "groq": settings.free_tier_groq_model,
        "openrouter": settings.free_tier_default_model,
    }.get(provider_name)
    if chosen:
        return chosen
    models = provider.list_models()
    if not models:
        raise OwnKeyInvalid()
    return str(models[0].id)


def own_key_model(own: OwnKey) -> tuple[BaseChatModel, str]:
    """A model on the visitor's account, built for this request only."""
    from models.provider_factory import ModelProviderFactory

    provider = ModelProviderFactory.get_provider(
        own.provider, config={"api_key": own.key}, use_cache=False
    )
    model_id = _default_model_id(own.provider, provider)
    return provider.create_model(model_id=model_id, temperature=0.0, max_tokens=2048), model_id
