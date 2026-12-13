"""The models a provider serves right now.

A catalogue is a claim about a provider's models, and it goes stale the
moment the provider retires a model or ships a new one. This module asks
the provider itself.

Three answer shapes are in the wild, and each provider speaks its own:

- the OpenAI protocol - ``GET {base}/models`` answers
  ``{"data": [{"id": ...}]}``. The base URL may or may not carry the ``/v1``
  segment, so both are tried;
- Anthropic - ``GET {base}/v1/models`` with the ``x-api-key`` header;
- Google - ``GET {base}/v1beta/models?key=...`` answers
  ``{"models": [{"name": "models/gemini-..."}]}``.

A provider that cannot be asked says so. Nothing here ever guesses a model,
and no key is ever printed: the key travels in a header and nowhere else.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional, Sequence

import httpx

# How long a provider gets to answer. The list is a convenience the settings
# panel asks for, not a request a visitor waits on.
DEFAULT_TIMEOUT_SECONDS = 8.0


class LiveModelUnavailable(Exception):
    """The provider could not be asked which models it serves."""


def _ids_from_payload(payload: Any, prefix: str = "") -> list[str]:
    """The model ids out of an answer, whatever shape it has."""
    if not isinstance(payload, dict):
        return []

    entries = payload.get("data") or payload.get("models") or []
    ids: list[str] = []
    for entry in entries:
        identifier: Optional[str]
        if isinstance(entry, str):
            identifier = entry
        elif isinstance(entry, dict):
            identifier = entry.get("id") or entry.get("name")
        else:
            continue
        if not identifier:
            continue
        identifier = str(identifier)
        if prefix and identifier.startswith(prefix):
            identifier = identifier[len(prefix) :]
        ids.append(identifier)
    return sorted(set(ids))


def _get(
    url: str, headers: dict[str, str], params: Optional[dict[str, str]], timeout: float
) -> Any:
    """One request, with the provider's own failure turned into a message."""
    try:
        response = httpx.get(url, headers=headers, params=params, timeout=timeout)
    except Exception as exc:  # noqa: BLE001 - any transport failure is one fact
        raise LiveModelUnavailable(f"the provider did not answer: {exc}") from exc

    if response.status_code != 200:
        raise LiveModelUnavailable(f"the provider answered HTTP {response.status_code}")

    try:
        return response.json()
    except Exception as exc:  # noqa: BLE001 - an unreadable body is a failure too
        raise LiveModelUnavailable("the provider answered with something that is not JSON") from exc


def openai_compatible_models(
    base_url: str,
    api_key: Optional[str],
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> list[str]:
    """The models an OpenAI-compatible endpoint serves right now.

    The base URL of an OpenAI-compatible provider carries the ``/v1`` segment
    or does not - DeepSeek's endpoint does not, most others do - so the
    listing is asked at both shapes and the first answer wins.
    """
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    candidates = [f"{base}/models"]
    if not base.endswith("/v1"):
        candidates.append(f"{base}/v1/models")

    last_error: Optional[LiveModelUnavailable] = None
    for url in candidates:
        try:
            payload = _get(url, headers, None, timeout)
        except LiveModelUnavailable as exc:
            last_error = exc
            continue
        models = _ids_from_payload(payload)
        if models:
            return models

    raise last_error or LiveModelUnavailable("the provider carries no model list")


def anthropic_models(
    base_url: str,
    api_key: Optional[str],
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> list[str]:
    """The models Anthropic serves right now."""
    base = base_url.rstrip("/")
    url = f"{base}/models" if base.endswith("/v1") else f"{base}/v1/models"
    headers = {"x-api-key": api_key or "", "anthropic-version": "2023-06-01"}
    return _ids_from_payload(_get(url, headers, None, timeout))


def google_models(
    base_url: str,
    api_key: Optional[str],
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> list[str]:
    """The models Google serves right now.

    Google names its models ``models/gemini-...``; the id the rest of the
    product uses is the part after the slash.
    """
    base = base_url.rstrip("/")
    url = f"{base}/models" if base.endswith("/v1beta") else f"{base}/v1beta/models"
    payload = _get(url, {}, {"key": api_key or ""}, timeout)
    return _ids_from_payload(payload, prefix="models/")


def discover_openai_compatible_endpoint(
    candidates: Sequence[tuple[str, str]],
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> Optional[str]:
    """The first candidate endpoint that answers the OpenAI model list.

    A candidate is a pair - the address of the runtime and the path prefix
    it serves the OpenAI-compatible API under - because a local runtime does
    not always serve it at the root: Docker Model Runner serves it under
    ``/engines/v1``, most others under ``/v1``.

    Every candidate is asked at once and the answers are read in the order
    the candidates are given, so the preferred runtime wins when two of them
    are running. The answer is the base URL an OpenAI client can be pointed
    at: the address and the prefix together.
    """
    if not candidates:
        return None

    def probe(candidate: tuple[str, str]) -> Optional[str]:
        address, prefix = candidate
        base = f"{address}{prefix}"
        try:
            response = httpx.get(f"{base}/models", timeout=timeout)
        except Exception:  # noqa: BLE001 - a runtime that is not there is not a failure
            return None
        if response.status_code != 200:
            return None
        return base

    with ThreadPoolExecutor(max_workers=len(candidates)) as pool:
        answers = list(pool.map(probe, candidates))

    for answer in answers:
        if answer:
            return answer
    return None
