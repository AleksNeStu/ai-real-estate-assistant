"""
Model provider factory for creating and managing LLM providers.

This module provides a unified interface for accessing different model
providers and their models.

Memory note
-----------
On a small, memory-capped host the app baseline sits ~20 MB
over the cap because every provider module (``langchain_openai``,
``langchain_anthropic``, ``langchain_google_genai``, etc.) is imported
eagerly at startup — even when only one provider (``zai``) is in use.
The OS kills the instance on the first memory spike.

To stay under a tight cap without changing the public deployment plan, we
load provider modules lazily when the hosting platform asks for it. That
platform sets the ``RENDER`` environment variable automatically; locally and
on other PaaS providers the eager path is preserved (no behavior change, no
surprise in tests or local dev).
"""

import importlib
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple, Type

from langchain_core.language_models import BaseChatModel

from config.settings import settings

# Base provider class is needed for type checks and is cheap to import.
from .providers.base import ModelInfo, ModelProvider

logger = logging.getLogger(__name__)

# Detect the memory-capped hosting environment for lazy-loading optimization.
# The platform sets RENDER=true automatically on its services. Locally
# and on other PaaS, this env var is unset/false, so we use the
# fast eager-import path (no behavior change in dev / CI / other
# deployments).
IS_RENDER = os.environ.get("RENDER") == "true"


def _class_name_for(provider: str) -> str:
    """Map provider slug to its expected class name.

    Convention in this repo: ``models/providers/<slug>.py`` defines
    ``<Capitalized>Provider``. Most providers follow a simple
    first-letter-uppercase rule, but a few have brand-style casing
    (e.g. ``OpenAI`` not ``Openai``); those live in
    ``_CLASS_NAME_OVERRIDES``.
    """
    if provider in _CLASS_NAME_OVERRIDES:
        return _CLASS_NAME_OVERRIDES[provider]
    return provider[0].upper() + provider[1:] + "Provider"


# Providers whose class name doesn't follow the simple
# "Capitalize(slug) + 'Provider'" rule. Keys are slugs, values are
# the exact class name defined in models/providers/<slug>.py.
_CLASS_NAME_OVERRIDES: Dict[str, str] = {
    "openai": "OpenAIProvider",  # not "OpenaiProvider"
    "deepseek": "DeepSeekProvider",  # not "DeepseekProvider"
    "openrouter": "OpenRouterProvider",  # not "OpenrouterProvider"
    "opencode": "OpenCodeProvider",  # not "OpencodeProvider"
    "huggingface": "HuggingFaceProvider",  # not "HuggingfaceProvider"
    "minimax": "MiniMaxProvider",  # not "MinimaxProvider"
}


# Provider slug -> module path (relative to apps/api). Module is loaded
# lazily on first use on a memory-capped host, eagerly on other environments.
_PROVIDER_MODULES: Dict[str, str] = {
    "openai": "models.providers.openai",
    "anthropic": "models.providers.anthropic",
    "google": "models.providers.google",
    "grok": "models.providers.grok",
    "deepseek": "models.providers.deepseek",
    "openrouter": "models.providers.openrouter",
    "groq": "models.providers.groq",
    "mistral": "models.providers.mistral",
    "qwen": "models.providers.qwen",
    "zai": "models.providers.zai",
    "moonshot": "models.providers.moonshot",
    "opencode": "models.providers.opencode",
    "together": "models.providers.together",
    "fireworks": "models.providers.fireworks",
    "huggingface": "models.providers.huggingface",
    "local": "models.providers.local",
    "ollama": "models.providers.ollama",
    "minimax": "models.providers.minimax",
    "nvidia": "models.providers.nvidia",
}
_PROVIDER_CLASS_NAMES: Dict[str, str] = {name: _class_name_for(name) for name in _PROVIDER_MODULES}


def _load_provider_class(name: str) -> Type[ModelProvider]:
    """Import a provider module and return its provider class.

    Caches the class in ``_PROVIDERS`` so subsequent calls skip the
    import overhead.
    """
    if name in _PROVIDERS:
        return _PROVIDERS[name]
    module_path = _PROVIDER_MODULES.get(name)
    if module_path is None:
        available = ", ".join(_PROVIDER_MODULES.keys())
        raise ValueError(f"Unknown provider '{name}'. Available providers: {available}")
    class_name = _PROVIDER_CLASS_NAMES[name]
    module = importlib.import_module(module_path)
    cls: Type[ModelProvider] = getattr(module, class_name)
    _PROVIDERS[name] = cls
    return cls


# Provider slug -> settings attribute for API key lookup
_PROVIDER_KEY_MAP: Dict[str, Optional[str]] = {
    "openai": settings.openai_api_key,
    "anthropic": settings.anthropic_api_key,
    "google": settings.google_api_key,
    "grok": settings.grok_api_key,
    "deepseek": settings.deepseek_api_key,
    "openrouter": settings.openrouter_api_key,
    "groq": settings.groq_api_key,
    "mistral": settings.mistral_api_key,
    "qwen": settings.qwen_api_key,
    "zai": settings.zhipuai_api_key,
    "moonshot": settings.moonshot_api_key,
    "opencode": settings.opencode_api_key,
    "together": settings.together_api_key,
    "fireworks": settings.fireworks_api_key,
    "huggingface": settings.huggingface_api_key,
    "minimax": settings.minimax_api_key,
    "nvidia": settings.nvidia_api_key,
}

# Provider slug -> the settings attribute that holds its API key. The map
# above is a snapshot taken when this module was imported; this one names
# where the live value lives, so a provider created later reads the key the
# settings carry NOW. A deployment that sets a key at runtime
# (`settings.update_api_key`) then gets the key it just set, and a caller
# that patches the settings gets its own values instead of the machine's.
_PROVIDER_KEY_SETTINGS: Dict[str, str] = {
    "openai": "openai_api_key",
    "anthropic": "anthropic_api_key",
    "google": "google_api_key",
    "grok": "grok_api_key",
    "deepseek": "deepseek_api_key",
    "openrouter": "openrouter_api_key",
    "groq": "groq_api_key",
    "mistral": "mistral_api_key",
    "qwen": "qwen_api_key",
    "zai": "zhipuai_api_key",
    "moonshot": "moonshot_api_key",
    "opencode": "opencode_api_key",
    "together": "together_api_key",
    "fireworks": "fireworks_api_key",
    "huggingface": "huggingface_api_key",
    "minimax": "minimax_api_key",
    "nvidia": "nvidia_api_key",
}

# Provider slug -> the environment variables that carry its API key, in the
# order the provider module itself reads them. This is the one place the
# FACTORY names them: the deployment sets the variable, the provider module
# reads it, and the factory resolves it live - so a key rotated in the running
# process is picked up without a restart.
PROVIDER_ENV_VARS: Dict[str, Tuple[str, ...]] = {
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
    "google": ("GOOGLE_API_KEY",),
    "grok": ("XAI_API_KEY", "GROK_API_KEY"),
    "deepseek": ("DEEPSEEK_API_KEY",),
    "openrouter": ("OPENROUTER_API_KEY",),
    "groq": ("GROQ_API_KEY",),
    "mistral": ("MISTRAL_API_KEY",),
    "qwen": ("DASHSCOPE_API_KEY",),
    "zai": ("ZHIPUAI_API_KEY", "ZAI_API_KEY"),
    "moonshot": ("MOONSHOT_API_KEY",),
    "opencode": ("OPENCODE_API_KEY",),
    "together": ("TOGETHER_API_KEY",),
    "fireworks": ("FIREWORKS_API_KEY",),
    "huggingface": ("HUGGINGFACE_API_KEY",),
    "minimax": ("REALT_MINIMAX_API_KEY", "MINIMAX_API_KEY"),
    "nvidia": ("NVIDIA_API_KEY",),
}

# The values the settings were built with. A settings value that DIFFERS from
# this snapshot was written at runtime (`update_api_key`, or a caller that
# patched the settings) and is therefore the newer value; a settings value
# that still matches it is only the environment as it was at startup.
_PROVIDER_KEY_SNAPSHOT: Dict[str, Optional[str]] = dict(_PROVIDER_KEY_MAP)


def key_fingerprint(api_key: Optional[str]) -> str:
    """A short fingerprint of an API key, good within this process.

    The caches key on this, never on the key itself: a fingerprint says
    "the same key" without the key being readable in a cache key, a log line
    or a failure message. It is Python's own salted hash: the salt is new in
    every process, so a fingerprint that got out says nothing about the key.
    """
    if not isinstance(api_key, str) or not api_key:
        return ""
    return f"{hash(api_key) & 0xFFFFFFFFFFFFFFFF:016x}"


# "your-minimax-api-key", "sk-your-openai-key", "sk-ant-your-...": the examples of
# an .env file that nobody filled in.
_PLACEHOLDER = re.compile(r"^(sk-)?(ant-)?(or-)?your[-_]", re.IGNORECASE)


def resolve_api_key(provider_name: str) -> Optional[str]:
    """The API key this provider carries right now; an unfilled example is none."""
    key = _resolve_api_key(provider_name)
    return None if key and _PLACEHOLDER.match(key.strip()) else key


def _resolve_api_key(provider_name: str) -> Optional[str]:
    """The value the deployment holds for this provider's key.

    The environment is read at call time, so a key rotated in the running
    process - a failover rotating to the next key, an operator writing the
    variable - is picked up without a restart. The settings object is a
    snapshot of the environment taken when the process started; where it
    holds a DIFFERENT value than it was built with, something wrote it at
    runtime and that value is the newer one, so it wins.
    """
    attribute = _PROVIDER_KEY_SETTINGS.get(provider_name)
    settings_value = getattr(settings, attribute, None) if attribute else None
    if not isinstance(settings_value, str):
        settings_value = None

    if settings_value and settings_value != _PROVIDER_KEY_SNAPSHOT.get(provider_name):
        return settings_value

    for env_var in PROVIDER_ENV_VARS.get(provider_name, ()):
        env_value = os.getenv(env_var)
        if env_value:
            return env_value

    if settings_value:
        return settings_value
    return _PROVIDER_KEY_MAP.get(provider_name)


def provider_key_fingerprint(provider_name: str) -> str:
    """The fingerprint of the key this provider carries right now.

    It is the second half of every cache key that holds a provider or a
    model: the same provider under a different key is a different object.
    """
    return key_fingerprint(resolve_api_key(provider_name))


def _bootstrap_providers_eager() -> None:
    """Pre-import every provider module. Used when the host is not memory-capped."""
    for name in _PROVIDER_MODULES:
        _load_provider_class(name)


# Registry of available providers. Populated eagerly on import outside
# a memory-capped host, lazily on the first `get_provider` call there.
_PROVIDERS: Dict[str, Type[ModelProvider]] = {}

# Cache of instantiated providers, keyed by (provider name, key fingerprint).
# The fingerprint is part of the key: the same provider under a different key
# is a different object, and a rotated key never reads the stale one.
_instances: Dict[Tuple[str, str], ModelProvider] = {}


# Eager load only when the host is not memory-capped. Local dev / CI / other PaaS
# keeps the original behavior so existing tests and DX are unchanged.
if not IS_RENDER:
    _bootstrap_providers_eager()


def get_default_llm() -> Optional[ModelProvider]:
    """
    Probe the configured default LLM provider for readiness.

    Used by ``/ready`` (``apps/api/api/routers/monitoring.py``) for the
    LLM readiness check. Returns the provider instance when the default
    provider is configured AND its ``validate_connection`` probe passes;
    otherwise returns ``None`` so the readiness check can mark the LLM
    subsystem as unhealthy without raising.

    Returns:
        A ``ModelProvider`` instance if reachable and configured; ``None``
        if the default provider is unset, has no API key, or fails the
        connection probe.

    Notes:
        - Intentionally cheap: ``validate_connection`` does a minimal
          upstream round-trip (not a full chat completion). Suitable for
          ``/ready`` call frequency.
        - Does NOT cascade through the multi-key failover path; the
          readiness signal is the *configured* default, not whichever
          key currently rotates through failover. Operators wanting the
          failover-aware readiness can call the cascade directly via
          ``utils.free_tier.get_llm_for_free_user`` or similar.
    """
    try:
        provider_name = getattr(settings, "default_provider", None)
        if not provider_name:
            logger.debug("get_default_llm: no default_provider configured")
            return None

        instance = ModelProviderFactory.get_provider(provider_name)
        is_valid, error = instance.validate_connection()
        if not is_valid:
            logger.warning(
                "get_default_llm: default provider %s validation failed: %s",
                provider_name,
                error,
            )
            return None
        return instance
    except Exception as e:
        logger.warning("get_default_llm: unexpected probe failure: %s", e)
        return None


class ModelProviderFactory:
    """
    Factory for creating and managing model providers.

    This class provides a centralized way to access all available providers
    and their models.
    """

    # Class-level aliases for backward compatibility with tests and
    # callers that reference these as class attributes. The aliases
    # point to the same module-level dicts, so ``patch.dict`` on the
    # class attribute mutates the shared dict (and vice versa).
    _PROVIDERS = _PROVIDERS  # type: ignore[assignment]
    _PROVIDER_MODULES = _PROVIDER_MODULES  # type: ignore[assignment]
    _PROVIDER_KEY_MAP = _PROVIDER_KEY_MAP  # type: ignore[assignment]
    _instances = _instances  # type: ignore[assignment]

    @classmethod
    def list_providers(cls) -> List[str]:
        """
        List all available provider names.

        Returns:
            List of provider names (e.g., ['openai', 'anthropic', ...])
        """
        return list(_PROVIDER_MODULES.keys())

    @classmethod
    def get_provider(
        cls, provider_name: str, config: Optional[Dict[str, Any]] = None, use_cache: bool = True
    ) -> ModelProvider:
        """
        Get a provider instance by name.

        Args:
            provider_name: Name of the provider (e.g., 'openai', 'anthropic')
            config: Optional configuration dictionary
            use_cache: Whether to use cached instances (default: True)

        Returns:
            ModelProvider instance

        Raises:
            ValueError: If provider_name is not recognized
        """
        if provider_name not in _PROVIDER_MODULES:
            available = ", ".join(cls.list_providers())
            raise ValueError(
                f"Unknown provider '{provider_name}'. Available providers: {available}"
            )

        # The cache is keyed on the provider AND on the fingerprint of the key
        # the instance carries. A key rotated in the running process must not
        # be answered with the instance that holds the old one.
        explicit_config = config is not None

        # Prepare config with defaults from settings
        if config is None:
            config = {}

        # Inject API key if not present. The key is resolved live: the
        # environment is read now, so a rotated key is picked up without a
        # restart. The import-time snapshot is the fallback for a provider
        # whose settings carry no such attribute.
        if "api_key" not in config:
            api_key = resolve_api_key(provider_name)
            if api_key:
                config["api_key"] = api_key
            elif _resolve_api_key(provider_name):
                # An unfilled example. The provider module would read the same
                # variable on its own and take it for a key.
                config["api_key"] = None

        cache_key = (provider_name, key_fingerprint(config.get("api_key")))

        # An explicit config is honoured as given, so it never reads the
        # cache; without one the cached instance is reused.
        if use_cache and not explicit_config:
            cached = _instances.get(cache_key)
            if cached is not None:
                return cached

        # Create new instance (triggers the lazy module load on a
        # memory-capped host)
        provider_class = _load_provider_class(provider_name)
        provider = provider_class(config=config)

        # Cache if requested
        if use_cache:
            _instances[cache_key] = provider

        return provider

    @classmethod
    def list_all_models(cls, include_unavailable: bool = True) -> List[ModelInfo]:
        """
        List all available models from all providers.

        Args:
            include_unavailable: Whether to include models from providers
                                 with connection issues

        Returns:
            List of ModelInfo objects from all providers
        """
        all_models = []

        for provider_name in cls.list_providers():
            try:
                # Use cached provider (will use settings API keys)
                provider = cls.get_provider(provider_name)

                # Check connection if requested
                if not include_unavailable:
                    is_valid, error = provider.validate_connection()
                    if not is_valid:
                        continue

                models = provider.list_models()
                all_models.extend(models)

            except Exception as e:
                logger.warning("Could not load models from %s: %s", provider_name, e)
                continue

        return all_models

    @classmethod
    def get_model_by_id(cls, model_id: str) -> Optional[tuple[ModelProvider, ModelInfo]]:
        """
        Find a model by its ID across all providers.

        Args:
            model_id: Model identifier (e.g., 'gpt-4o', 'claude-3-5-sonnet-20241022')

        Returns:
            Tuple of (provider, model_info) if found, None otherwise
        """
        for provider_name in cls.list_providers():
            try:
                provider = cls.get_provider(provider_name)
                model_info = provider.get_model_info(model_id)

                if model_info:
                    return provider, model_info

            except Exception:
                continue

        return None

    @classmethod
    def create_model(
        cls,
        model_id: str,
        provider_name: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        streaming: bool = True,
        **kwargs: Any,
    ) -> BaseChatModel:
        """
        Create a model instance by ID.

        Args:
            model_id: Model identifier
            provider_name: Optional provider name (auto-detected if not provided)
            temperature: Temperature for generation
            max_tokens: Maximum number of tokens to generate
            streaming: Whether to enable streaming
            **kwargs: Additional model-specific parameters

        Returns:
            Configured LangChain chat model instance

        Raises:
            ValueError: If model not found or provider not available
        """
        # Apply defaults from settings if not provided
        if temperature is None:
            temperature = settings.default_temperature

        if max_tokens is None:
            max_tokens = settings.default_max_tokens

        # If provider specified, use it directly
        if provider_name:
            provider = cls.get_provider(provider_name)
            return provider.create_model(
                model_id=model_id,
                temperature=temperature,
                max_tokens=max_tokens,
                streaming=streaming,
                **kwargs,
            )

        # Auto-detect provider
        result = cls.get_model_by_id(model_id)
        if not result:
            raise ValueError(
                f"Model '{model_id}' not found in any provider. "
                f"Available providers: {', '.join(cls.list_providers())}"
            )

        provider, model_info = result
        return provider.create_model(
            model_id=model_id,
            temperature=temperature,
            max_tokens=max_tokens,
            streaming=streaming,
            **kwargs,
        )

    @classmethod
    def get_available_providers(cls) -> List[tuple[str, bool, Optional[str]]]:
        """
        Get list of providers with their availability status.

        Returns:
            List of tuples: (provider_name, is_available, error_message)
        """
        results = []

        for provider_name in cls.list_providers():
            try:
                provider = cls.get_provider(provider_name)
                is_valid, error = provider.validate_connection()
                results.append((provider_name, is_valid, error))

            except Exception as e:
                results.append((provider_name, False, str(e)))

        return results

    @classmethod
    def register_provider(cls, name: str, provider_class: Type[ModelProvider]) -> None:
        """
        Register a custom provider.

        Args:
            name: Name of the provider
            provider_class: Provider class (must inherit from ModelProvider)
        """
        if not issubclass(provider_class, ModelProvider):
            raise TypeError("Provider class must inherit from ModelProvider")

        _PROVIDERS[name] = provider_class

        # Clear the cache for this provider - every entry it holds, whatever
        # key it was built with.
        for cache_key in [key for key in _instances if key[0] == name]:
            del _instances[cache_key]
        return None

    @classmethod
    def clear_cache(cls) -> None:
        """Clear all cached provider instances."""
        _instances.clear()
        return None


def get_model_display_info(model_info: ModelInfo) -> Dict[str, Any]:
    """
    Get formatted display information for a model.

    Args:
        model_info: ModelInfo object

    Returns:
        Dictionary with formatted display information
    """
    info = {
        "name": model_info.display_name,
        "id": model_info.id,
        "provider": model_info.provider_name,
        "context": f"{model_info.context_window:,} tokens",
        "capabilities": [c.value for c in model_info.capabilities],
    }

    if model_info.pricing:
        info["cost"] = (
            f"${model_info.pricing.input_price_per_1m:.2f} / "
            f"${model_info.pricing.output_price_per_1m:.2f} per 1M tokens"
        )
    else:
        info["cost"] = "Free (local)"

    if model_info.description:
        info["description"] = model_info.description

    if model_info.recommended_for:
        info["recommended_for"] = model_info.recommended_for

    return info
