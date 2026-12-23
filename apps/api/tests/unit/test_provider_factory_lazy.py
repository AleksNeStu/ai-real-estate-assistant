"""Tests for the environment-conditional lazy provider loading in
``models.provider_factory``.

The factory loads provider modules eagerly on local dev / CI (no
``RENDER`` env var) and lazily on Render (``RENDER=true``) to stay
under the 512 MB free-tier memory cap.

These tests pin both behaviours so a future refactor doesn't break
either environment. We use ``importlib.reload`` on the factory
module so the module-level ``if not IS_RENDER`` branch is re-evaluated
under the patched env var, without disturbing already-loaded provider
modules in ``sys.modules`` (which would break sibling tests that mock
``models.providers.*``).
"""

from __future__ import annotations

import importlib
import sys
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def _the_factory_everyone_else_uses():
    """Put the module back that the other tests hold.

    A second copy left behind is the one the application imports from then on,
    while a later test in the same process patches the first: its stub never
    answers, and the request goes to the real provider.
    """
    import models
    import models.provider_factory as original

    yield
    sys.modules["models.provider_factory"] = original
    models.provider_factory = original


def _reload_factory_with_env(monkeypatch: pytest.MonkeyPatch, render: bool):
    """Reload the factory module with a controlled RENDER env var.

    We only drop ``models.provider_factory`` from ``sys.modules`` and
    reload it; provider submodules are left in place so any sibling
    tests mocking them aren't disturbed.
    """
    sys.modules.pop("models.provider_factory", None)
    if render:
        monkeypatch.setenv("RENDER", "true")
    else:
        monkeypatch.delenv("RENDER", raising=False)
    return importlib.import_module("models.provider_factory")


def test_non_render_eager_loads_all_providers(monkeypatch):
    """Without ``RENDER=true``, every provider module is imported at
    factory load time. ``_PROVIDERS`` is fully populated."""
    factory = _reload_factory_with_env(monkeypatch, render=False)

    # Eager path populates the class registry with all 13 providers.
    assert len(factory._PROVIDERS) == len(factory._PROVIDER_MODULES)
    for slug, module_path in factory._PROVIDER_MODULES.items():
        assert slug in factory._PROVIDERS, (
            f"Expected {slug} to be eagerly loaded in non-Render mode"
        )
        cls = factory._PROVIDERS[slug]
        assert cls.__module__ == module_path
        assert cls.__name__ == factory._PROVIDER_CLASS_NAMES[slug]


def test_render_laziness_defers_module_imports(monkeypatch):
    """On Render (``RENDER=true``), no provider module is imported at
    factory load. Classes are resolved only on first ``get_provider``
    call for that slug."""
    factory = _reload_factory_with_env(monkeypatch, render=True)
    ProviderCls = factory.ModelProviderFactory

    # Lazy path: registry empty at import time.
    assert factory._PROVIDERS == {}, (
        f"Expected empty _PROVIDERS on Render, got: {list(factory._PROVIDERS.keys())}"
    )

    # get_provider('zai') triggers exactly one module import.
    with patch("importlib.import_module", wraps=importlib.import_module) as spy:
        ProviderCls.get_provider("zai")
    imported_modules = [
        call.args[0] for call in spy.call_args_list if call.args and isinstance(call.args[0], str)
    ]
    zai_imports = [m for m in imported_modules if m == "models.providers.zai"]
    assert zai_imports, (
        f"Expected get_provider('zai') to import models.providers.zai, "
        f"but got calls: {imported_modules}"
    )

    # And the registry is now populated for that one slug.
    assert "zai" in factory._PROVIDERS


def test_class_name_resolution_acronym_brands():
    """Brand-style class names (OpenAI, DeepSeek, OpenRouter,
    OpenCode) must map correctly, not collapse to ``OpenaiProvider``
    etc."""
    factory = importlib.import_module("models.provider_factory")
    for slug, expected in [
        ("openai", "OpenAIProvider"),
        ("deepseek", "DeepSeekProvider"),
        ("openrouter", "OpenRouterProvider"),
        ("opencode", "OpenCodeProvider"),
        ("anthropic", "AnthropicProvider"),
        ("zai", "ZaiProvider"),
        ("groq", "GroqProvider"),
    ]:
        actual = factory._class_name_for(slug)
        assert actual == expected, f"{slug}: expected {expected}, got {actual}"


def test_unknown_provider_raises(monkeypatch):
    factory = _reload_factory_with_env(monkeypatch, render=True)
    ProviderCls = factory.ModelProviderFactory
    with pytest.raises(ValueError, match="Unknown provider"):
        ProviderCls.get_provider("nonexistent_llm")


def test_get_provider_works_after_lazy_load(monkeypatch):
    """End-to-end: on Render, a single get_provider call resolves a
    class, instantiates it, caches it, and a second call returns the
    same instance."""
    factory = _reload_factory_with_env(monkeypatch, render=True)
    ProviderCls = factory.ModelProviderFactory

    p1 = ProviderCls.get_provider("groq")
    p2 = ProviderCls.get_provider("groq")
    assert p1 is p2  # cached
    assert "groq" in factory._PROVIDERS
    assert factory._PROVIDERS["groq"].__name__ == "GroqProvider"


def test_non_render_get_provider_returns_cached(monkeypatch):
    """Eager mode: get_provider returns cached instance and the
    registry is already populated."""
    factory = _reload_factory_with_env(monkeypatch, render=False)
    ProviderCls = factory.ModelProviderFactory

    p1 = ProviderCls.get_provider("anthropic")
    p2 = ProviderCls.get_provider("anthropic")
    assert p1 is p2
    assert "anthropic" in factory._PROVIDERS


# --- get_default_llm readiness probe (Phase C.6 latent-bug regression) ---
#
# ``/ready`` (``apps/api/api/routers/monitoring.py``) imports
# ``get_default_llm`` from this module. Before 2026-10-19 the symbol did
# not exist, so a fresh boot crashed during the readiness check. These
# four tests pin the four behaviours the readiness check relies on:
# (1) no default_provider -> None (no raise);
# (2) valid connection -> provider instance (truthy);
# (3) invalid connection -> None (no raise, just unhealthy);
# (4) get_provider raises -> None (no raise out of the readiness path).


def test_get_default_llm_returns_none_when_no_default_provider(monkeypatch):
    factory = _reload_factory_with_env(monkeypatch, render=False)
    monkeypatch.setattr(factory.settings, "default_provider", None)
    assert factory.get_default_llm() is None


def test_get_default_llm_returns_provider_instance_when_connection_valid(monkeypatch):
    factory = _reload_factory_with_env(monkeypatch, render=False)

    fake = MagicMock()
    fake.validate_connection.return_value = (True, None)
    monkeypatch.setattr(factory.settings, "default_provider", "openai")
    monkeypatch.setattr(
        factory.ModelProviderFactory,
        "get_provider",
        classmethod(lambda cls, name: fake),
    )

    assert factory.get_default_llm() is fake


def test_get_default_llm_returns_none_when_connection_invalid(monkeypatch):
    factory = _reload_factory_with_env(monkeypatch, render=False)

    fake = MagicMock()
    fake.validate_connection.return_value = (False, "no api key configured")
    monkeypatch.setattr(factory.settings, "default_provider", "openai")
    monkeypatch.setattr(
        factory.ModelProviderFactory,
        "get_provider",
        classmethod(lambda cls, name: fake),
    )

    assert factory.get_default_llm() is None


def test_get_default_llm_swallows_exceptions(monkeypatch):
    factory = _reload_factory_with_env(monkeypatch, render=False)

    def _raise(cls, name):
        raise RuntimeError("upstream down")

    monkeypatch.setattr(factory.settings, "default_provider", "openai")
    monkeypatch.setattr(
        factory.ModelProviderFactory,
        "get_provider",
        classmethod(_raise),
    )

    assert factory.get_default_llm() is None


# --- New providers shipped in Phase D.3 (2026-10-20) ---
#
# Together AI + Fireworks AI + HuggingFace Inference Router. Each must:
# (1) be discoverable via ``ModelProviderFactory.list_providers()``;
# (2) have a brand-correct class name (``HuggingFaceProvider``, not the
#     default heuristic ``HuggingfaceProvider``);
# (3) ship a non-trivial ``list_models()`` so the UI dropdown isn't empty.


def test_new_providers_register_in_factory(monkeypatch):
    factory = _reload_factory_with_env(monkeypatch, render=False)
    providers = factory.ModelProviderFactory.list_providers()
    for slug in ("together", "fireworks", "huggingface"):
        assert slug in providers, f"Missing from list_providers(): {slug}"

    # Class-name resolution for the brand-acronym case.
    assert factory._class_name_for("huggingface") == "HuggingFaceProvider"


def test_new_providers_have_curated_model_catalogs(monkeypatch):
    """Each new provider must ship at least 4 curated models so the UI
    dropdown offers real choice on day one."""
    factory = _reload_factory_with_env(monkeypatch, render=False)
    expected = [
        ("together", "TogetherProvider"),
        ("fireworks", "FireworksProvider"),
        ("huggingface", "HuggingFaceProvider"),
    ]
    for slug, cls_name in expected:
        cls = factory._PROVIDERS[slug]
        assert cls.__name__ == cls_name, f"{slug}: expected class {cls_name}, got {cls.__name__}"
        models = cls({}).list_models()
        assert len(models) >= 4, f"{slug}: expected ≥4 curated models, got {len(models)}"
        for m in models:
            assert m.provider_name  # display_name populated
            assert m.id  # stable id
            assert m.context_window > 0
