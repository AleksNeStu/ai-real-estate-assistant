"""What the providers serve right now, against what the catalogue says.

The catalogue is a hand-written claim about a provider's models. It is
useful - it carries the context window, the price and the capabilities that
a provider's own API does not - and it goes stale: a provider retires a
model or ships a new one, and the catalogue keeps naming the old ones.

This service asks the provider itself and compares the two answers:

- **served** - the provider offers the model the catalogue names;
- **gone** - the catalogue names a model the provider no longer offers;
- **new** - the provider offers a model the catalogue does not name.

The comparison is by prefix, because a provider often serves a dated
variant of the id the catalogue carries: "gpt-4o" and "gpt-4o-2024-08-06"
are the same model, while "gpt-4o" and "gpt-4o-mini" are not. Only a
version stamp counts as a variant - a word does not.
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Iterable, Optional, Sequence

from models.provider_factory import (
    _PROVIDER_KEY_SETTINGS,
    _PROVIDER_MODULES,
    ModelProviderFactory,
)
from models.providers.live import LiveModelUnavailable

logger = logging.getLogger(__name__)

# A version stamp: digits and dashes, starting with a digit. "2024-08-06"
# and "20260101" are the same model under two names; "mini" is another model.
_VERSION_STAMP = re.compile(r"^\d[\d-]*$")


@dataclass
class LiveProviderModels:
    """What one provider serves right now, against its catalogue."""

    provider: str
    display_name: str
    """Whether the provider answered."""
    reachable: bool
    """The models the provider serves, read from its own API."""
    models: list[str] = field(default_factory=list)
    """Where the answer came from: the provider's own API, or nothing."""
    source: str = "none"
    """Why the provider could not answer, when it could not."""
    error: Optional[str] = None
    """When the question was asked."""
    checked_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    """Catalogue models the provider no longer offers."""
    gone: list[str] = field(default_factory=list)
    """Provider models the catalogue does not name."""
    new: list[str] = field(default_factory=list)


def configured_providers(settings: Any) -> list[str]:
    """The registered providers this deployment holds a key for.

    The list of providers comes from the factory registry and the key of
    each from the settings the deployment was built with - so a provider
    added to the registry is counted as soon as it has a key, and a
    deployment that carries a key for the twelfth provider is no longer
    reported as carrying none.

    Ollama has no key: it is local, and the probe is what finds it.
    """
    configured: list[str] = []
    for slug in _PROVIDER_MODULES:
        attribute = _PROVIDER_KEY_SETTINGS.get(slug)
        if not attribute:
            continue
        if getattr(settings, attribute, None):
            configured.append(slug)
    return configured


def _is_served(catalogue_id: str, live_ids: Sequence[str]) -> bool:
    """Whether a live id is the catalogue's model under another name."""
    for live_id in live_ids:
        if live_id == catalogue_id:
            return True
        if live_id.startswith(f"{catalogue_id}-"):
            if _VERSION_STAMP.match(live_id[len(catalogue_id) + 1 :]):
                return True
    return False


def compare(catalogue_ids: Iterable[str], live_ids: Sequence[str]) -> tuple[list[str], list[str]]:
    """The catalogue models that are gone, and the provider models that are new."""
    catalogue = [str(identifier) for identifier in catalogue_ids]
    live = [str(identifier) for identifier in live_ids]

    gone = [identifier for identifier in catalogue if not _is_served(identifier, live)]
    new = [
        live_id
        for live_id in live
        if not any(_is_served(catalogue_id, [live_id]) for catalogue_id in catalogue)
    ]
    return gone, new


def _catalogue_ids(provider_name: str) -> list[str]:
    """The model ids the catalogue names for a provider."""
    try:
        provider = ModelProviderFactory.get_provider(provider_name)
    except Exception as exc:  # noqa: BLE001 - a broken provider is reported, not raised
        logger.warning("The provider %r could not be built: %s", provider_name, exc)
        return []
    return [model.id for model in provider.list_models()]


def live_models(provider_name: str) -> LiveProviderModels:
    """What one provider serves right now.

    The provider is asked at its own endpoint. A provider that cannot be
    asked, or that refuses, is reported with the reason - never with an
    empty list that reads like "it serves nothing".
    """
    try:
        provider = ModelProviderFactory.get_provider(provider_name)
    except Exception as exc:  # noqa: BLE001 - an unknown provider is a fact, not a crash
        return LiveProviderModels(
            provider=provider_name,
            display_name=provider_name,
            reachable=False,
            error=str(exc),
        )

    state = LiveProviderModels(
        provider=provider_name,
        display_name=provider.display_name,
        reachable=False,
    )

    try:
        models = provider.list_available_models()
    except LiveModelUnavailable as exc:
        state.error = str(exc)
        return state
    except Exception as exc:  # noqa: BLE001 - any failure is the provider's, reported
        state.error = f"the provider could not be asked: {exc}"
        return state

    if models is None:
        state.error = "the provider cannot be asked which models it serves"
        return state

    state.reachable = True
    state.source = "provider-api"
    state.models = sorted(set(models))
    state.gone, state.new = compare(_catalogue_ids(provider_name), state.models)
    return state


async def live_models_async(provider_name: str) -> LiveProviderModels:
    """What one provider serves right now, off the event loop."""
    return await asyncio.to_thread(live_models, provider_name)


async def live_models_for(providers: Sequence[str]) -> list[LiveProviderModels]:
    """What several providers serve right now, asked in parallel."""
    if not providers:
        return []
    return list(await asyncio.gather(*(live_models_async(name) for name in providers)))
