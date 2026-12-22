import types

import pytest
from fastapi import HTTPException

import api.dependencies as deps
from config.settings import settings
from models.provider_factory import ModelProviderFactory
from utils.model_errors import ModelBudgetSpent, ModelNotConfigured, NoModelAnswer


class FakeProvider:
    def __init__(self, config=None):
        self.config = config or {}
        self._models = [
            types.SimpleNamespace(id="model-a"),
            types.SimpleNamespace(id="model-b"),
        ]
        self.created = []

    def list_models(self):
        return self._models

    def create_model(self, model_id, temperature, max_tokens, **kwargs):
        self.created.append(
            dict(model_id=model_id, temperature=temperature, max_tokens=max_tokens, kwargs=kwargs)
        )
        return types.SimpleNamespace(stream=True, model_id=model_id)


@pytest.fixture(autouse=True)
def _clear_factory_cache():
    from api.dependencies import clear_llm_cache

    clear_llm_cache()
    yield
    clear_llm_cache()


async def test_get_llm_uses_default_provider_and_first_model(monkeypatch):
    settings.default_provider = "openai"
    settings.default_model = None
    fake = FakeProvider()
    monkeypatch.setattr(ModelProviderFactory, "_PROVIDERS", {"openai": lambda config=None: fake})
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: fake
    )
    llm = await deps.get_llm()
    assert getattr(llm, "model_id", None) == "model-a"
    assert fake.created and fake.created[0]["model_id"] == "model-a"
    assert "provider_name" not in fake.created[0]["kwargs"]


async def test_get_llm_raises_when_no_models(monkeypatch):
    settings.default_provider = "openai"
    settings.default_model = None
    fake = FakeProvider()
    fake._models = []
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: fake
    )
    with pytest.raises(NoModelAnswer):
        _ = await deps.get_llm()


async def test_get_llm_uses_user_model_preferences(monkeypatch):
    settings.default_provider = "openai"
    settings.default_model = None

    fake = FakeProvider()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: fake
    )

    class _Prefs:
        preferred_provider = "openai"
        preferred_model = "model-b"

    class _Mgr:
        def get_preferences(self, user_email: str):
            assert user_email == "u1@example.com"
            return _Prefs()

    monkeypatch.setattr(deps.user_model_preferences, "MODEL_PREFS_MANAGER", _Mgr())
    llm = await deps.get_llm(proven_email="u1@example.com")
    assert getattr(llm, "model_id", None) == "model-b"
    assert fake.created and fake.created[0]["model_id"] == "model-b"


async def test_get_llm_falls_back_when_preferred_model_fails(monkeypatch):
    settings.default_provider = "ollama"
    settings.default_model = "model-a"

    created: list[dict] = []

    class FailingProvider(FakeProvider):
        def create_model(self, model_id, temperature, max_tokens, **kwargs):
            raise RuntimeError("bad model")

    class WorkingProvider(FakeProvider):
        def create_model(self, model_id, temperature, max_tokens, **kwargs):
            created.append({"model_id": model_id})
            return types.SimpleNamespace(model_id=model_id)

    failing = FailingProvider()
    working = WorkingProvider()

    def _get_provider(name, config=None, use_cache=True):
        return failing if name == "openai" else working

    monkeypatch.setattr(ModelProviderFactory, "get_provider", _get_provider)

    class _Prefs:
        preferred_provider = "openai"
        preferred_model = "bad"

    class _Mgr:
        def get_preferences(self, user_email: str):
            return _Prefs()

    monkeypatch.setattr(deps.user_model_preferences, "MODEL_PREFS_MANAGER", _Mgr())
    llm = await deps.get_llm(proven_email="u1@example.com")
    assert getattr(llm, "model_id", None) == "model-a"
    assert created and created[0]["model_id"] == "model-a"


async def test_get_llm_falls_back_to_ollama_when_primary_provider_fails_and_ollama_running(
    monkeypatch,
):
    settings.default_provider = "openai"
    settings.default_model = None
    settings.ollama_default_model = "llama3.2:3b"

    class PrimaryProvider(FakeProvider):
        def create_model(self, model_id, temperature, max_tokens, **kwargs):
            raise RuntimeError("primary down")

    class OllamaProvider(FakeProvider):
        def validate_connection(self):
            return True, None

    primary = PrimaryProvider()
    ollama = OllamaProvider()

    def _get_provider(name, config=None, use_cache=True):
        if name == "ollama":
            return ollama
        return primary

    monkeypatch.setattr(ModelProviderFactory, "get_provider", _get_provider)

    llm = await deps.get_llm()
    assert getattr(llm, "model_id", None) == "llama3.2:3b"
    assert ollama.created and ollama.created[0]["model_id"] == "llama3.2:3b"


def test_create_llm_with_resolved_model_id_uses_ollama_default_model_when_missing(monkeypatch):
    settings.default_temperature = 0.0
    settings.default_max_tokens = 4096
    settings.ollama_default_model = "llama3.2:3b"

    class OllamaProvider(FakeProvider):
        def list_models(self):
            raise AssertionError(
                "list_models should not be called when ollama_default_model is set"
            )

    ollama = OllamaProvider()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: ollama
    )

    llm, resolved_model = deps._create_llm_with_resolved_model_id("ollama", None)
    assert resolved_model == "llama3.2:3b"
    assert getattr(llm, "model_id", None) == "llama3.2:3b"


async def test_get_optional_llm_returns_none_on_error(monkeypatch):
    async def _fail(proven_email=None, **_kwargs):
        raise RuntimeError("no llm")

    monkeypatch.setattr(deps, "get_llm", _fail)
    assert await deps.get_optional_llm() is None


class RefusingProvider(FakeProvider):
    """A provider that serves only the models it publishes."""

    def __init__(self, refuses=("MiniMax-M3.1-Flash",), models=None, config=None):
        super().__init__(config=config)
        self._refuses = set(refuses)
        if models is not None:
            self._models = models

    def create_model(self, model_id, temperature, max_tokens, **kwargs):
        if model_id in self._refuses:
            available = ", ".join(m.id for m in self._models)
            raise ValueError(f"Model '{model_id}' not available. Available: {available}")
        return super().create_model(model_id, temperature, max_tokens, **kwargs)


def test_a_provider_that_refuses_the_model_falls_back_to_its_own(monkeypatch):
    """One deployment names one model; a provider may serve another.

    The deployment's `DEFAULT_MODEL` belongs to the provider it was written
    for. Point the deployment at a different provider and the model id is a
    name that provider does not know - the request used to fail with a 500.
    The provider's own first choice answers instead.
    """
    settings.default_temperature = 0.0
    settings.default_max_tokens = 4096

    provider = RefusingProvider()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: provider
    )

    llm, resolved_model = deps._create_llm_with_resolved_model_id("nvidia", "MiniMax-M3.1-Flash")

    assert resolved_model == "model-a"
    assert getattr(llm, "model_id", None) == "model-a"
    assert provider.created and provider.created[0]["model_id"] == "model-a"


def test_a_provider_with_no_catalogue_keeps_its_refusal(monkeypatch):
    """A runtime that publishes no catalogue has nothing to fall back to."""
    settings.default_temperature = 0.0
    settings.default_max_tokens = 4096

    provider = RefusingProvider(models=[])
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: provider
    )

    with pytest.raises(ValueError, match="not available"):
        deps._create_llm_with_resolved_model_id("nvidia", "MiniMax-M3.1-Flash")


def test_the_refusal_survives_a_fallback_that_fails_too(monkeypatch):
    """The original refusal names the models the provider does serve."""
    settings.default_temperature = 0.0
    settings.default_max_tokens = 4096

    class BrokenFallback(RefusingProvider):
        def create_model(self, model_id, temperature, max_tokens, **kwargs):
            if model_id in self._refuses:
                return super().create_model(model_id, temperature, max_tokens, **kwargs)
            raise RuntimeError("the endpoint is down")

    provider = BrokenFallback()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: provider
    )

    with pytest.raises(ValueError, match="not available"):
        deps._create_llm_with_resolved_model_id("nvidia", "MiniMax-M3.1-Flash")


def test_a_provider_that_serves_the_model_is_left_alone(monkeypatch):
    """The fallback never touches a model the provider accepts."""
    settings.default_temperature = 0.0
    settings.default_max_tokens = 4096

    provider = FakeProvider()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: provider
    )

    llm, resolved_model = deps._create_llm_with_resolved_model_id("openai", "model-b")

    assert resolved_model == "model-b"
    assert getattr(llm, "model_id", None) == "model-b"
    assert len(provider.created) == 1


async def test_get_optional_llm_returns_llm_when_available(monkeypatch):
    async def _ok(proven_email=None, **_kwargs):
        return types.SimpleNamespace(model_id="m1")

    monkeypatch.setattr(deps, "get_llm", _ok)
    llm = await deps.get_optional_llm()
    assert getattr(llm, "model_id", None) == "m1"


def test_parse_rag_qa_request_uses_body_payload():
    payload = deps.RagQaRequest(question="q1", top_k=3, provider="openai", model="m1")
    out = deps.parse_rag_qa_request(payload=payload)
    assert out.question == "q1"
    assert out.top_k == 3
    assert out.provider == "openai"
    assert out.model == "m1"


def test_parse_rag_qa_request_rejects_empty_question():
    with pytest.raises(HTTPException) as exc:
        _ = deps.parse_rag_qa_request(payload=None, question="   ")
    assert exc.value.status_code == 400


def test_parse_rag_qa_request_builds_from_query_params():
    out = deps.parse_rag_qa_request(
        payload=None,
        question="q2",
        top_k=2,
        provider="ollama",
        model=None,
    )
    assert out.question == "q2"
    assert out.top_k == 2
    assert out.provider == "ollama"
    assert out.model is None


@pytest.fixture
def open_deployment(monkeypatch):
    """An open deployment with a budget of one answer a day."""
    from utils import free_tier

    monkeypatch.setattr(settings, "llm_test_double", False)
    monkeypatch.setattr(settings, "demo_api_key_bypass", True)
    monkeypatch.setattr(settings, "free_tier_enabled", True)
    monkeypatch.setattr(free_tier, "get_settings", lambda: settings)
    monkeypatch.setattr(
        free_tier,
        "_rate_limiter",
        free_tier.FreeTierRateLimiter(hourly_limit=100, daily_limit=100, global_daily_budget=1),
    )
    return free_tier


def _visitor(headers: dict[str, str] | None = None):
    from starlette.requests import Request

    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "method": "POST", "path": "/", "headers": raw})


async def test_a_spent_budget_is_told_and_no_model_answers(open_deployment):
    await open_deployment.get_free_tier_rate_limiter().check("seed")

    with pytest.raises(ModelBudgetSpent):
        await deps.get_llm(request=_visitor())
    # Where the endpoint has an answer of its own there is simply no model.
    assert await deps.get_optional_llm(request=_visitor()) is None
    assert deps.get_optional_llm_with_details(
        proven_email=None,
        provider_override="openai",
        model_override="model-x",
        request=_visitor(),
    ) == (None, None, None)


def test_a_visitor_does_not_choose_what_the_deployment_pays_for(open_deployment, monkeypatch):
    """A provider and a model in the request are for a caller of the deployment."""
    asked: list[str] = []

    class Cheap:
        model_name = "cheap"

    monkeypatch.setattr(settings, "free_tier_provider_cascade", ["minimax"])
    monkeypatch.setitem(open_deployment._PROVIDERS_BY_NAME, "minimax", lambda: Cheap())
    monkeypatch.setattr(
        ModelProviderFactory,
        "get_provider",
        lambda name, config=None, use_cache=True: asked.append(name),
    )

    _llm, provider, model = deps.get_optional_llm_with_details(
        proven_email=None,
        provider_override="anthropic",
        model_override="the-expensive-one",
        request=_visitor(),
    )

    assert (provider, model) == ("minimax", "cheap")
    assert "anthropic" not in asked


async def test_any_key_answers_when_the_default_provider_has_none(monkeypatch):
    """One key in the environment is a configured assistant."""
    monkeypatch.setattr(settings, "llm_test_double", False)
    monkeypatch.setattr(settings, "demo_api_key_bypass", False)
    monkeypatch.setattr(settings, "default_provider", "minimax")
    monkeypatch.setattr(settings, "default_model", None)
    monkeypatch.setattr(deps, "resolve_api_key", lambda name: "k" if name == "mistral" else None)
    built: list[str] = []

    def _create(name, _model):
        built.append(name)
        if name != "mistral":
            raise RuntimeError("no key")
        return object(), "mistral-small-latest"

    monkeypatch.setattr(deps, "_create_llm_with_resolved_model_id", _create)
    monkeypatch.setattr(deps, "_create_llm", lambda name, model: _create(name, model)[0])
    monkeypatch.setattr(ModelProviderFactory, "get_provider", lambda *a, **k: _DeadRuntime())

    assert await deps.get_llm() is not None
    assert built[-1] == "mistral"


async def test_without_any_key_the_reason_is_told(monkeypatch):
    monkeypatch.setattr(settings, "llm_test_double", False)
    monkeypatch.setattr(settings, "demo_api_key_bypass", False)
    monkeypatch.setattr(deps, "resolve_api_key", lambda _name: None)

    def _create(_name, _model):
        raise RuntimeError("key required")

    monkeypatch.setattr(deps, "_create_llm", _create)
    monkeypatch.setattr(ModelProviderFactory, "get_provider", lambda *a, **k: _DeadRuntime())

    with pytest.raises(ModelNotConfigured) as caught:
        await deps.get_llm()
    assert caught.value.status_code == 503
    assert caught.value.detail["code"] == "model_not_configured"


class _DeadRuntime:
    def validate_connection(self):
        return False, "not running"


def test_get_optional_llm_with_details_uses_explicit_overrides(monkeypatch):
    settings.default_provider = "openai"
    settings.default_model = None
    fake = FakeProvider()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: fake
    )
    llm, provider, model = deps.get_optional_llm_with_details(
        proven_email=None,
        provider_override="openai",
        model_override="model-b",
    )
    assert getattr(llm, "model_id", None) == "model-b"
    assert provider == "openai"
    assert model == "model-b"


def test_get_optional_llm_with_details_ignores_preferences_on_exception(monkeypatch):
    settings.default_provider = "openai"
    settings.default_model = None
    fake = FakeProvider()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: fake
    )

    class _Mgr:
        def get_preferences(self, user_email: str):
            raise RuntimeError("prefs down")

    monkeypatch.setattr(deps.user_model_preferences, "MODEL_PREFS_MANAGER", _Mgr())

    llm, provider, model = deps.get_optional_llm_with_details(
        proven_email="u1@example.com",
        provider_override=None,
        model_override=None,
    )
    assert getattr(llm, "model_id", None) == "model-a"
    assert provider == "openai"
    assert model == "model-a"


def test_get_optional_llm_with_details_uses_preferred_provider_when_model_override_only(
    monkeypatch,
):
    settings.default_provider = "openai"
    settings.default_model = None

    fake = FakeProvider()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: fake
    )

    class _Prefs:
        preferred_provider = "ollama"
        preferred_model = None

    class _Mgr:
        def get_preferences(self, user_email: str):
            assert user_email == "u1@example.com"
            return _Prefs()

    monkeypatch.setattr(deps.user_model_preferences, "MODEL_PREFS_MANAGER", _Mgr())

    llm, provider, model = deps.get_optional_llm_with_details(
        proven_email="u1@example.com",
        provider_override=None,
        model_override="model-b",
    )
    assert getattr(llm, "model_id", None) == "model-b"
    assert provider == "ollama"
    assert model == "model-b"


def test_get_optional_llm_with_details_returns_none_on_explicit_failure(monkeypatch):
    class FailingProvider(FakeProvider):
        def create_model(self, model_id, temperature, max_tokens, **kwargs):
            raise RuntimeError("bad model")

    settings.default_provider = "openai"
    settings.default_model = None
    failing = FailingProvider()
    monkeypatch.setattr(
        ModelProviderFactory, "get_provider", lambda name, config=None, use_cache=True: failing
    )

    llm, provider, model = deps.get_optional_llm_with_details(
        proven_email=None,
        provider_override="openai",
        model_override="model-b",
    )
    assert llm is None
    assert provider == "openai"
    assert model == "model-b"


def test_get_optional_llm_with_details_falls_back_when_preferred_model_fails(monkeypatch):
    settings.default_provider = "ollama"
    settings.default_model = "model-a"

    class FailingProvider(FakeProvider):
        def create_model(self, model_id, temperature, max_tokens, **kwargs):
            raise RuntimeError("bad model")

    failing = FailingProvider()
    working = FakeProvider()

    def _get_provider(name, config=None, use_cache=True):
        return failing if name == "openai" else working

    monkeypatch.setattr(ModelProviderFactory, "get_provider", _get_provider)

    class _Prefs:
        preferred_provider = "openai"
        preferred_model = "bad"

    class _Mgr:
        def get_preferences(self, user_email: str):
            return _Prefs()

    monkeypatch.setattr(deps.user_model_preferences, "MODEL_PREFS_MANAGER", _Mgr())

    llm, provider, model = deps.get_optional_llm_with_details(
        proven_email="u1@example.com",
        provider_override=None,
        model_override=None,
    )
    assert getattr(llm, "model_id", None) == "model-a"
    assert provider == "ollama"
    assert model == "model-a"
