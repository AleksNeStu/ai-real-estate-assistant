"""
Free tier rate limiting and LLM cascade for unauthenticated/demo users.

Provides hourly/daily request limits and cascades through the providers the
deployment can afford, in the order the cascade is configured
(FREE_TIER_PROVIDER_CASCADE; DEFAULT_FREE_TIER_CASCADE when it names none).
A visitor may put one provider of that cascade first (free_tier_choices).

The cascade is walked twice: once to find the providers whose client can be
built, and once more, at call time, to find the one that can actually
answer. A provider that builds and then fails — depleted credits, a rate
limit, an outage — must not end the request; the next provider takes over.

When nothing can answer, the request ends with the reason
(``utils.model_errors``) and never with a prepared text.
"""

import asyncio
import contextvars
import functools
import ipaddress
import logging
import time
from collections import defaultdict
from typing import Any, Callable, Optional, Sequence, cast

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field
from starlette.requests import Request

from config.settings import get_settings
from utils.model_errors import (
    ModelBudgetSpent,
    NoModelAnswer,
    OwnKeyLimit,
    OwnKeyRefused,
    VisitorLimitReached,
    switched_off,
)
from utils.own_key import own_key_of

logger = logging.getLogger(__name__)

# How many checks pass between two sweeps of the dead buckets.
SWEEP_EVERY_CHECKS = 100

# The reason the limiter gives when the shared daily budget is spent.
DEMO_BUDGET_EXHAUSTED = "Demo daily budget exhausted"

# How long a provider that could not be built stays out of the cascade.
PROVIDER_UNAVAILABLE_TTL_SECONDS = 300

# The cascade a deployment walks when it names none of its own. Google is not in
# it: the terms of its free Gemini tier do not cover visitors from the EEA,
# Switzerland and the UK, so a deployment with a paid key names it itself.
DEFAULT_FREE_TIER_CASCADE = ["minimax", "groq", "ollama", "openrouter"]

# Where each provider of the cascade answers from, so a visitor can choose an
# aggregator or a region. The region is where the provider is based and
# serves its API from, as the provider states it; it is a label for the
# visitor's choice, not a legal statement about data residency.
#
# The map holds the region only. The label the visitor reads is the
# provider's own display name, so the name of a provider lives in one place
# - its class - and not twice.
PROVIDER_REGIONS: dict[str, str] = {
    "openai": "us",
    "anthropic": "us",
    "google": "us",
    "grok": "us",
    "deepseek": "cn",
    "openrouter": "aggregator",
    "groq": "us",
    "mistral": "eu",
    "qwen": "cn",
    "zai": "cn",
    "moonshot": "cn",
    "opencode": "aggregator",
    "together": "aggregator",
    "fireworks": "aggregator",
    "huggingface": "aggregator",
    "local": "local",
    "ollama": "local",
    "minimax": "cn",
    "nvidia": "us",
}

# The provider that answered the current request. The chat route puts a fresh
# holder here for each request and the cascade writes the name into it; the
# holder is a mutable dict so the name survives the copied contexts LangChain
# runs callbacks in.
_ANSWERED_BY: contextvars.ContextVar[Optional[dict[str, str]]] = contextvars.ContextVar(
    "free_tier_answered_by", default=None
)


def track_answering_provider() -> dict[str, str]:
    """Start recording which provider answers this request; returns the record."""
    holder: dict[str, str] = {}
    _ANSWERED_BY.set(holder)
    return holder


def _record_answer(name: str) -> None:
    holder = _ANSWERED_BY.get()
    if holder is not None:
        holder["provider"] = name
        holder.pop("failure", None)


def _record_failure(code: str) -> None:
    """Why the model did not answer. The agent turns the exception into text,
    so the reason travels next to it."""
    holder = _ANSWERED_BY.get()
    if holder is not None:
        holder["failure"] = code


class FreeTierRateLimiter:
    """In-memory limits: two windows per visitor and one daily budget for all.

    A limit of 0 is no limit.
    """

    def __init__(
        self,
        hourly_limit: int = 20,
        daily_limit: int = 200,
        global_daily_budget: int = 0,
    ) -> None:
        self.hourly_limit = hourly_limit
        self.daily_limit = daily_limit
        # Requests per day across ALL callers; 0 = no global cap. A per-address
        # limit cannot protect a paid key from many addresses, this can.
        self.global_daily_budget = global_daily_budget
        self._hourly: dict[str, list[float]] = defaultdict(list)
        self._daily: dict[str, list[float]] = defaultdict(list)
        self._global: list[float] = []
        self._lock = asyncio.Lock()
        self._checks_since_sweep = 0

    async def check(self, key: Optional[str], cost: int = 1) -> tuple[bool, Optional[str], int]:
        """Check if request is allowed.

        `key` is the visitor the two windows belong to; None counts against
        the shared budget only (a signed-in caller). `cost` is how many model
        calls the request makes; it counts against the shared budget only.
        Returns (allowed, reason_if_blocked, retry_after_seconds).
        """
        now = time.monotonic()

        async with self._lock:
            hour_cutoff = now - 3600
            day_cutoff = now - 86400

            if key is not None:
                self._hourly[key] = [t for t in self._hourly[key] if t > hour_cutoff]
                self._daily[key] = [t for t in self._daily[key] if t > day_cutoff]

                if self.daily_limit > 0 and len(self._daily[key]) >= self.daily_limit:
                    retry_after = int(self._daily[key][0] + 86400 - now) + 1
                    return False, "Daily limit exceeded", max(retry_after, 1)

                if self.hourly_limit > 0 and len(self._hourly[key]) >= self.hourly_limit:
                    retry_after = int(self._hourly[key][0] + 3600 - now) + 1
                    return False, "Hourly limit exceeded", max(retry_after, 1)

            if self.global_daily_budget > 0:
                self._global = [t for t in self._global if t > day_cutoff]
                if len(self._global) + cost > self.global_daily_budget:
                    return False, DEMO_BUDGET_EXHAUSTED, self._budget_retry_after(now)
                self._global.extend([now] * cost)

            # Only an admitted request counts against the visitor: a question
            # nobody answered is not one they used.
            if key is not None:
                self._hourly[key].append(now)
                self._daily[key].append(now)

                self._checks_since_sweep += 1
                if self._checks_since_sweep >= SWEEP_EVERY_CHECKS:
                    self._sweep(now)
                    self._checks_since_sweep = 0

            return True, None, 0

    def _budget_retry_after(self, now: float) -> int:
        """Seconds until the oldest answer of the day leaves the budget."""
        oldest = self._global[0] if self._global else now
        return max(int(oldest + 86400 - now) + 1, 1)

    def _sweep(self, now: float) -> None:
        """Drop the buckets that no live request belongs to.

        The limiter is keyed by address, and the addresses of a public demo
        are not a fixed set — every visitor brings a new one. A bucket whose
        last request is older than a day is dead weight, so it goes; without
        the sweep the dictionary grows with every address the demo has ever
        seen.
        """
        cutoff = now - 86400
        stale = [key for key, times in self._daily.items() if not times or times[-1] <= cutoff]
        for key in stale:
            self._daily.pop(key, None)
            self._hourly.pop(key, None)

    @property
    def budget_exhausted(self) -> bool:
        """True when the shared daily budget of paid model calls is spent.

        Read without the lock: a cheap look at a list that only grows under
        the lock. It refuses a request nobody counted; it never admits one.
        """
        if self.global_daily_budget <= 0:
            return False
        cutoff = time.monotonic() - 86400
        self._global = [t for t in self._global if t > cutoff]
        return len(self._global) >= self.global_daily_budget

    @property
    def budget_retry_after(self) -> int:
        """Seconds until the shared budget has room again."""
        return self._budget_retry_after(time.monotonic())

    def get_usage(self, key: str) -> dict[str, int]:
        """Return current usage counts for a key."""
        now = time.monotonic()
        hourly = len([t for t in self._hourly.get(key, []) if t > now - 3600])
        daily = len([t for t in self._daily.get(key, []) if t > now - 86400])
        return {"hourly_used": hourly, "daily_used": daily}

    def reset(self) -> None:
        self._hourly.clear()
        self._daily.clear()
        self._global.clear()


# Module-level singleton
_rate_limiter: Optional[FreeTierRateLimiter] = None


def get_free_tier_rate_limiter() -> FreeTierRateLimiter:
    global _rate_limiter
    if _rate_limiter is None:
        settings = get_settings()
        _rate_limiter = FreeTierRateLimiter(
            hourly_limit=settings.free_tier_hourly_limit,
            daily_limit=settings.free_tier_daily_limit,
            global_daily_budget=settings.demo_llm_daily_budget,
        )
    return _rate_limiter


def client_ip(request: Request) -> str:
    """The address of the caller, as the edge knows it.

    A deployment behind a reverse proxy or a Cloudflare Worker sees the
    edge's address on the socket, not the visitor's. The header the edge sets
    carries the real address, and it is the header the limit is counted
    against — otherwise every visitor of the public demo shares one bucket.

    The order is the order of trust. `cf-connecting-ip` is written by the
    edge itself and a browser cannot override it, so it comes first. In
    `x-forwarded-for` only the RIGHT-most hop is read: it is the one the
    nearest proxy appended. The left-most entries are whatever the browser
    sent - a caller who rotates them would get a fresh bucket per request.
    """
    edge = (request.headers.get("cf-connecting-ip") or "").strip()
    if edge:
        return edge
    hops = [hop.strip() for hop in (request.headers.get("x-forwarded-for") or "").split(",")]
    hops = [hop for hop in hops if hop]
    # A hop inside the deployment's own network (the frontend container, a
    # reverse proxy on the node) is not the visitor: it is skipped from the
    # right, or every visitor would share the proxy's bucket.
    for hop in reversed(hops):
        if not _is_internal_address(hop):
            return hop
    if hops:
        return hops[-1]
    return request.client.host if request.client else "unknown"


_INTERNAL_NETWORKS = tuple(
    ipaddress.ip_network(net)
    for net in (
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    )
)


def _is_internal_address(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return any(address in net for net in _INTERNAL_NETWORKS)


def request_is_anonymous(request: Request) -> bool:
    """True when the request proves no session and the deployment is open.

    A token is a claim until it is verified: a request that sends
    `Authorization: Bearer anything` is as anonymous as one that sends
    nothing, or the limits would cost one header to escape.
    """
    if not get_settings().demo_api_key_bypass:
        return False
    authorization = (request.headers.get("authorization") or "").strip()
    token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    token = token or (request.cookies.get("access_token") or "").strip()
    if not token:
        return True
    try:
        from core.jwt import verify_access_token

        verify_access_token(token)
    except Exception:  # noqa: BLE001 - any failure proves nothing
        return True
    return False


async def admit_model_call(
    request: Request,
    cost: int = 1,
    *,
    anonymous: Optional[bool] = None,
    open_route: bool = False,
) -> Optional[NoModelAnswer]:
    """Count this request; None admits it, a reason does not.

    An open deployment answers with its own provider key, so every caller
    counts against its daily budget - a signed-in one too, or an account would
    be all it takes to spend the key without an end. The two windows of a
    single visitor hold for the anonymous only.

    Nothing is counted when nobody unknown can spend: a private deployment has
    checked the API key, the test double is free, and a request with its own key
    is paid by the visitor. ``open_route`` is for a route that asks for no API
    key on any deployment - it is counted everywhere.

    The decision stays on the request, so the model dependency reads the same
    one instead of making a second.
    """
    if off := switched_off():
        request.state.model_admission = off
        return off
    settings = get_settings()
    if settings.llm_test_double or own_key_of(request):
        return None
    if not settings.demo_api_key_bypass and not open_route:
        return None
    if anonymous is None:
        anonymous = request_is_anonymous(request)
    allowed, reason, retry_after = await get_free_tier_rate_limiter().check(
        client_ip(request) if anonymous else None, cost=cost
    )
    refusal: Optional[NoModelAnswer] = None
    if not allowed:
        kind = ModelBudgetSpent if reason == DEMO_BUDGET_EXHAUSTED else VisitorLimitReached
        refusal = kind(retry_after=retry_after)
    request.state.model_admission = refusal or True
    return refusal


def llm_spend_guard(cost: int = 1, *, refuse: bool = True):
    """FastAPI dependency: count what this endpoint spends on the model.

    `cost` is the number of model calls the endpoint makes. With
    ``refuse=False`` a request over the limit goes on without a model: that is
    for an endpoint that has an honest answer of its own, such as a forecast
    computed from the sales.
    """

    async def _guard(request: Request) -> None:
        refusal = await admit_model_call(request, cost=cost)
        if refusal is not None and refuse:
            raise refusal

    return _guard


def model_refusal(request: Optional[Request]) -> Optional[NoModelAnswer]:
    """Why this request may not reach a model on the deployment's account.

    The guard of the endpoint has usually decided already. An endpoint without
    one is still held to the shared budget.
    """
    if request is None:
        return None
    decided = getattr(request.state, "model_admission", None)
    if decided is not None:
        return decided if isinstance(decided, NoModelAnswer) else None
    settings = get_settings()
    if not settings.demo_api_key_bypass or settings.llm_test_double:
        return None
    limiter = get_free_tier_rate_limiter()
    if limiter.budget_exhausted:
        return ModelBudgetSpent(retry_after=limiter.budget_retry_after)
    return None


def _try_create_minimax() -> Optional[BaseChatModel]:
    """Try to create an LLM using MiniMax.

    MiniMax is the demo's primary: the key is already provisioned and paid
    for, so the demo does not depend on somebody else's free tier.
    """
    settings = get_settings()
    if not settings.minimax_api_key:
        return None

    try:
        from models.provider_factory import ModelProviderFactory

        provider = ModelProviderFactory.get_provider("minimax")
        model_id = settings.minimax_default_model
        return provider.create_model(model_id=model_id, temperature=0.0, max_tokens=2048)
    except Exception:
        return None


def _try_create_openrouter_free() -> Optional[BaseChatModel]:
    """Try to create an LLM using OpenRouter's free models."""
    settings = get_settings()
    if not settings.openrouter_api_key:
        return None

    try:
        from models.provider_factory import ModelProviderFactory

        provider = ModelProviderFactory.get_provider("openrouter")
        free_ids = cast(list[str], getattr(provider, "get_free_model_ids", lambda: [])())
        model_id = settings.free_tier_default_model
        if model_id not in free_ids and free_ids:
            model_id = free_ids[0]
        if not model_id:
            return None
        return provider.create_model(model_id=model_id, temperature=0.0, max_tokens=2048)
    except Exception:
        return None


def _try_create_groq() -> Optional[BaseChatModel]:
    """Try to create an LLM using Groq's LPU.

    Groq's free tier is the cascade's standing answer when the paid one is
    dry: the key belongs to the deployment, the models are served today, and
    the API is fast enough for a demo. The model is the deployment's choice
    (``FREE_TIER_GROQ_MODEL``), because the provider's own list is a curated
    one and the cascade must not pick a model the API refuses.
    """
    settings = get_settings()
    if not settings.groq_api_key:
        return None

    try:
        from models.provider_factory import ModelProviderFactory

        provider = ModelProviderFactory.get_provider("groq")
        model_id = settings.free_tier_groq_model
        return provider.create_model(model_id=model_id, temperature=0.0, max_tokens=2048)
    except Exception:
        return None


def _try_create_google_flash() -> Optional[BaseChatModel]:
    """Try to create an LLM using Google Gemini Flash (has free tier).

    The model must be one Google still serves. gemini-2.0-flash was retired on
    2026-06-01, and the provider does not check the id it is handed - it builds
    the client and lets the request fail with a 404. So the cascade picked a
    model that cannot answer, and the fallback that was supposed to carry the
    free tier carried nothing. The provider's own current GA model is the one
    named here, the same one its connection check uses.
    """
    settings = get_settings()
    if not settings.google_api_key:
        return None

    try:
        from models.provider_factory import ModelProviderFactory

        provider = ModelProviderFactory.get_provider("google")
        return provider.create_model(model_id="gemini-3.8-flash", temperature=0.0, max_tokens=2048)
    except Exception:
        return None


def _try_create_local() -> Optional[BaseChatModel]:
    """Try to create an LLM using a local OpenAI-compatible runtime.

    The runtime's own list of models is the catalogue here - there is no
    curated list to fall back on, because the runtime serves whatever the
    machine holds. The first model it serves is the one the cascade answers
    with; a runtime that serves none is not a runtime the cascade can use.
    """
    try:
        from models.provider_factory import ModelProviderFactory

        provider = ModelProviderFactory.get_provider("local")
        ok, _ = provider.validate_connection()
        if not ok:
            return None

        models = provider.list_available_models() or []
        if not models:
            return None

        return provider.create_model(model_id=models[0], temperature=0.0, max_tokens=2048)
    except Exception:
        return None


def _try_create_ollama() -> Optional[BaseChatModel]:
    """Try to create an LLM using local Ollama."""
    settings = get_settings()
    if not getattr(settings, "ollama_default_model", None):
        return None

    try:
        from models.provider_factory import ModelProviderFactory

        provider = ModelProviderFactory.get_provider("ollama")
        ok, _ = provider.validate_connection()
        if not ok:
            return None
        return provider.create_model(
            model_id=settings.ollama_default_model, temperature=0.0, max_tokens=2048
        )
    except Exception:
        return None


def _try_create_mistral() -> Optional[BaseChatModel]:
    """Try to create an LLM using Mistral, the EU choice.

    Built only when the deployment holds a Mistral key AND names "mistral" in
    its cascade: a key in the environment is not a licence for the public to
    spend it.
    """
    settings = get_settings()
    if not settings.mistral_api_key:
        return None

    try:
        from models.provider_factory import ModelProviderFactory

        provider = ModelProviderFactory.get_provider("mistral")
        return provider.create_model(
            model_id="mistral-small-latest", temperature=0.0, max_tokens=2048
        )
    except Exception:
        return None


def _try_create_deepseek() -> Optional[BaseChatModel]:
    """Try to create an LLM using DeepSeek; offered only when the cascade names it."""
    settings = get_settings()
    if not settings.deepseek_api_key:
        return None

    try:
        from models.provider_factory import ModelProviderFactory

        provider = ModelProviderFactory.get_provider("deepseek")
        return provider.create_model(model_id="deepseek-chat", temperature=0.0, max_tokens=2048)
    except Exception:
        return None


def _try_create_generic(provider_name: str) -> Optional[BaseChatModel]:
    """Build any registered provider that has no bespoke builder.

    The provider's own catalogue names the models it serves and the first
    entry is the one it answers with by default, so the generic builder
    needs no per-provider knowledge: the registry holds the provider, the
    catalogue holds the model, and the factory holds the client.

    A provider without a key cannot be built and is skipped - the cascade
    moves on to the next one.
    """
    try:
        from models.provider_factory import ModelProviderFactory, resolve_api_key
    except Exception:  # noqa: BLE001 - the factory is optional at import time
        return None

    if not resolve_api_key(provider_name):
        return None

    try:
        provider = ModelProviderFactory.get_provider(provider_name)
        models = provider.list_models()
        if not models:
            return None
        return provider.create_model(model_id=models[0].id, temperature=0.0, max_tokens=2048)
    except Exception:  # noqa: BLE001 - a provider that cannot build is skipped
        return None


def _provider_label(provider_name: str) -> str:
    """The provider's own display name - the picker shows the name, not the slug."""
    try:
        from models.provider_factory import ModelProviderFactory

        return ModelProviderFactory.get_provider(provider_name).display_name
    except Exception:  # noqa: BLE001 - the slug is the fallback label
        return provider_name


# The builders that carry logic of their own: a reasoning effort, a free
# model pick, a pinned model, a local connection probe.
_BESPOKE_BUILDERS: dict[str, Callable[[], Optional[BaseChatModel]]] = {
    "minimax": _try_create_minimax,
    "groq": _try_create_groq,
    "google": _try_create_google_flash,
    "local": _try_create_local,
    "ollama": _try_create_ollama,
    "openrouter": _try_create_openrouter_free,
    "mistral": _try_create_mistral,
    "deepseek": _try_create_deepseek,
}


def _registered_provider_slugs() -> tuple[str, ...]:
    """The providers the factory registry holds - the one list of providers.

    The registry is the source of truth; this module never keeps a roster of
    its own, so a provider added to the registry answers through the cascade
    without a change here.
    """
    try:
        from models.provider_factory import _PROVIDER_MODULES

        return tuple(_PROVIDER_MODULES)
    except Exception:  # noqa: BLE001 - the factory is optional at import time
        return ()


# Every registered provider, and the builder that serves it. The bespoke
# builders win; the rest get the generic one, bound to their name once so
# the built-client cache can recognise it.
_PROVIDERS_BY_NAME: dict[str, Callable[[], Optional[BaseChatModel]]] = {}
for _slug in _registered_provider_slugs():
    _PROVIDERS_BY_NAME[_slug] = _BESPOKE_BUILDERS.get(_slug) or functools.partial(
        _try_create_generic, _slug
    )
# A bespoke builder for a provider the registry does not hold would be lost
# otherwise; the registry is the source of truth, but the builder is not
# worth dropping.
for _slug, _builder in _BESPOKE_BUILDERS.items():
    _PROVIDERS_BY_NAME.setdefault(_slug, _builder)


class FreeTierProvidersUnavailable(NoModelAnswer):
    """Every provider of the free cascade failed to answer.

    The message names the providers and nothing else: the visitor gets the
    names, the raw provider error stays in the server log. A visitor who
    cannot get an answer has no use for a stack trace.
    """

    def __init__(self, failures: Sequence[tuple[str, str]]) -> None:
        self.failures = list(failures)
        names = ", ".join(name for name, _ in self.failures) or "none"
        super().__init__(f"No AI provider could answer ({names}). Please try again in a moment.")


def _own_key_failure(exc: Exception) -> NoModelAnswer:
    """What the provider's refusal of a visitor's own key means to them."""
    status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    name = type(exc).__name__
    if status_code in (401, 403) or "Authentication" in name or "PermissionDenied" in name:
        return OwnKeyRefused()
    if status_code in (402, 429) or "RateLimit" in name or "ResourceExhausted" in name:
        return OwnKeyLimit()
    return NoModelAnswer()


class CascadingFreeTierModel(BaseChatModel):
    """The free cascade, walked at call time.

    The cascade used to end at the first provider whose client could be
    *built*. A provider that builds and then fails — depleted prepaid
    credits, a rate limit, an outage — ended the request instead of the
    next provider taking over: a provider that is registered but cannot
    answer was a fallback that never fell back.

    This model tries the providers in order and moves on when one fails.
    It reports the providers that failed only when every one of them has
    failed, and then it names them rather than passing a provider's raw
    error to the visitor.
    """

    providers: list[tuple[str, Any]] = Field(default_factory=list)
    # The one provider here runs on the visitor's own key. Its error text may
    # quote the key, so only the kind of the error reaches the log.
    own_key: bool = False

    @property
    def _llm_type(self) -> str:
        return "cascading-free-tier"

    @property
    def model_name(self) -> str:
        """The name of the first provider — the context manager sizes the
        history against a model, and the first provider is the one that
        normally answers."""
        for _, model in self.providers:
            name = getattr(model, "model_name", None) or getattr(model, "model", None)
            if name:
                return str(name)
        return "gpt-4o-mini"

    def bind_tools(
        self,
        tools: Sequence[Any],
        *,
        tool_choice: Optional[str] = None,
        **kwargs: Any,
    ) -> Any:
        """Bind the tools on every provider that can carry them.

        A provider that cannot bind tools is dropped from the cascade
        rather than breaking it: the fallback exists to answer, and a
        provider that cannot answer with tools is not one of them.
        """
        bound: list[tuple[str, Any]] = []
        for name, model in self.providers:
            try:
                bound.append((name, model.bind_tools(tools, tool_choice=tool_choice, **kwargs)))
            except Exception as exc:  # noqa: BLE001 - a provider that cannot bind is skipped
                logger.warning("Free tier provider %s cannot bind tools: %s", name, exc)
        if not bound:
            return self
        return CascadingFreeTierModel(providers=bound, own_key=self.own_key)

    def _failed(self, name: str, exc: Exception) -> tuple[str, str]:
        if self.own_key:
            refusal = _own_key_failure(exc)
            logger.info("A visitor's own %s key failed: %s", name, type(exc).__name__)
            _record_failure(refusal.code)
            raise refusal from None
        logger.warning("Free tier provider %s failed: %s: %s", name, type(exc).__name__, exc)
        return (name, type(exc).__name__)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        failures: list[tuple[str, str]] = []
        for name, model in self.providers:
            try:
                message = model.invoke(messages, stop=stop, **kwargs)
            except Exception as exc:  # noqa: BLE001 - the cascade is the point
                failures.append(self._failed(name, exc))
                continue
            _record_answer(name)
            return ChatResult(generations=[ChatGeneration(message=message)])
        _record_failure(FreeTierProvidersUnavailable.code)
        raise FreeTierProvidersUnavailable(failures)

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        failures: list[tuple[str, str]] = []
        for name, model in self.providers:
            try:
                message = await model.ainvoke(messages, stop=stop, **kwargs)
            except Exception as exc:  # noqa: BLE001 - the cascade is the point
                failures.append(self._failed(name, exc))
                continue
            _record_answer(name)
            return ChatResult(generations=[ChatGeneration(message=message)])
        _record_failure(FreeTierProvidersUnavailable.code)
        raise FreeTierProvidersUnavailable(failures)


# The built clients, per provider. The factory is stored next to the client
# so a patched or replaced factory (a test, a configuration change) is never
# served a client built by the old one.
_BUILT_CLIENTS: dict[str, tuple[Any, BaseChatModel]] = {}

# The providers whose client could not be built, and until when they stay
# out of the cascade.
_UNAVAILABLE_UNTIL: dict[str, tuple[Any, float]] = {}


def reset_free_tier_provider_cache() -> None:
    """Forget the built clients (a configuration change, a test)."""
    _BUILT_CLIENTS.clear()
    _UNAVAILABLE_UNTIL.clear()


def _build_provider(provider_name: str) -> Optional[BaseChatModel]:
    """The client of one provider, built once and remembered."""
    factory = _PROVIDERS_BY_NAME.get(provider_name)
    if factory is None:
        # A slug that is not a registered provider used to disappear here:
        # the cascade walked past it and the deployment silently answered
        # with fewer providers than it asked for. It is named now.
        logger.error(
            "Free tier provider %r is not a registered provider - it has no "
            "builder and cannot answer. Registered providers: %s",
            provider_name,
            ", ".join(sorted(_PROVIDERS_BY_NAME)),
        )
        return None

    built = _BUILT_CLIENTS.get(provider_name)
    if built is not None and built[0] is factory:
        return built[1]

    unavailable = _UNAVAILABLE_UNTIL.get(provider_name)
    if unavailable is not None and unavailable[0] is factory and time.monotonic() < unavailable[1]:
        return None

    try:
        client = factory()
    except Exception as exc:  # noqa: BLE001 - a provider that cannot build is skipped
        logger.warning("Free tier provider %s could not be built: %s", provider_name, exc)
        client = None

    if client is None:
        _UNAVAILABLE_UNTIL[provider_name] = (
            factory,
            time.monotonic() + PROVIDER_UNAVAILABLE_TTL_SECONDS,
        )
        return None

    _BUILT_CLIENTS[provider_name] = (factory, client)
    return client


def _cascade(settings: Any) -> list[str]:
    """The providers this deployment's free tier walks, in order."""
    # Every provider that can answer is in this list. The order is the
    # order they are tried in, and a provider that fails at call time
    # hands the request over to the next one.
    return list(settings.free_tier_provider_cascade or DEFAULT_FREE_TIER_CASCADE)


def free_tier_choices() -> list[dict[str, str]]:
    """The providers a visitor may choose: the deployment's cascade, buildable now.

    Each one carries its id, a label and a region (``aggregator``, ``eu``,
    ``us``, ``cn``, ``local``) and nothing else - never a key, never a model a
    visitor cannot get.
    """
    settings = get_settings()
    if settings.llm_test_double or not settings.free_tier_enabled:
        return []
    choices: list[dict[str, str]] = []
    for name in _cascade(settings):
        if _build_provider(name) is None:
            continue
        region = PROVIDER_REGIONS.get(name, "other")
        choices.append({"id": name, "label": _provider_label(name), "region": region})
    return choices


def get_llm_for_free_user(preferred: Optional[str] = None) -> Optional[BaseChatModel]:
    """Cascade through free LLM providers in configured order.

    Returns a model that tries the providers in order at call time and
    moves on when one fails, or None if no provider can be built at all.
    ``preferred`` - the visitor's choice - goes first when it is part of the
    cascade; the rest still follow, so a choice never costs an answer.
    """
    settings = get_settings()
    if settings.llm_test_double:
        from core.test_double import get_test_double

        return get_test_double()

    if not settings.free_tier_enabled:
        return None

    cascade = _cascade(settings)
    if preferred and preferred in cascade:
        cascade = [preferred] + [name for name in cascade if name != preferred]

    providers: list[tuple[str, BaseChatModel]] = []
    for provider_name in cascade:
        client = _build_provider(provider_name)
        if client is not None:
            providers.append((provider_name, client))

    if not providers:
        return None

    return CascadingFreeTierModel(providers=providers)


def get_llm_for_own_key(request: Optional[Request]) -> Optional[tuple[BaseChatModel, str, str]]:
    """The model on the visitor's own key: (model, provider, model id), or None.

    It goes through the cascade class with one provider in it, so a refusal of
    the key ends as a reason the visitor can act on and no part of the key
    reaches a log.
    """
    own = own_key_of(request)
    if own is None:
        return None
    from utils.own_key import own_key_model

    try:
        model, model_id = own_key_model(own)
    except NoModelAnswer:
        raise
    except Exception as exc:  # noqa: BLE001 - the text may quote the key
        logger.info(
            "A model on a visitor's own %s key failed: %s", own.provider, type(exc).__name__
        )
        raise NoModelAnswer() from None
    cascade = CascadingFreeTierModel(providers=[(own.provider, model)], own_key=True)
    return cascade, own.provider, model_id
