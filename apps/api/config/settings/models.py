"""The application settings model and the functions that read it."""

import os

from pydantic import model_validator

from ._helpers import _dedupe_preserve_order
from .fields_access_auth import AccessAuthFields
from .fields_cache_observability import CacheObservabilityFields
from .fields_context_streaming import ContextStreamingFields
from .fields_core import CoreFields
from .fields_email import EmailFields
from .fields_feature_flags import FeatureFlagFields
from .fields_integrations import IntegrationFields
from .fields_llm_providers import LlmProviderFields
from .fields_models_llm import ModelLlmFields
from .fields_oauth import OAuthFields
from .fields_runtime_limits import RuntimeLimitFields


class AppSettings(
    ContextStreamingFields,
    IntegrationFields,
    CacheObservabilityFields,
    RuntimeLimitFields,
    ModelLlmFields,
    FeatureFlagFields,
    EmailFields,
    OAuthFields,
    AccessAuthFields,
    LlmProviderFields,
    CoreFields,
):
    """Application settings."""

    @property
    def max_upload_bytes(self) -> int:
        """The size limit an upload carries, in bytes.

        One value for the upload and for the sync that downloads a file:
        two copies of the same limit drift apart, and then one of them is
        the wrong one.
        """
        return self.request_max_upload_size_mb * 1024 * 1024

    class Config:
        """Pydantic config."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    @model_validator(mode="after")
    def _normalize_api_access_keys(self) -> "AppSettings":
        raw_primary = self.api_access_key
        primary = raw_primary.strip() if isinstance(raw_primary, str) else None
        if not primary:
            primary = None

        normalized_keys: list[str] = []
        for raw_key in self.api_access_keys or []:
            if not isinstance(raw_key, str):
                continue
            key = raw_key.strip()
            if not key:
                continue
            normalized_keys.append(key)

        # Include secondary key for rotation support
        raw_secondary = self.api_access_key_secondary
        secondary = raw_secondary.strip() if isinstance(raw_secondary, str) else None
        if secondary:
            normalized_keys.append(secondary)

        keys = _dedupe_preserve_order(normalized_keys)

        # If no keys from api_access_keys list, use primary as first key
        if not keys and primary:
            keys = [primary]
        # If we only have secondary key but also have primary, prepend primary
        if keys and primary and primary not in keys:
            keys = [primary] + keys

        keys = _dedupe_preserve_order(keys)

        # SECURITY: No default API key fallback. All environments require explicit key.
        # This prevents accidental deployment without proper authentication.
        self.api_access_keys = keys
        self.api_access_key = keys[0] if keys else None
        return self

    @model_validator(mode="after")
    def _parse_provider_api_keys(self) -> "AppSettings":
        """
        Parse multiple API keys per provider from environment variables.

        Environment variables format (supports CSV):
        - OPENAI_API_KEYS=sk-key1,sk-key2,sk-key3
        - ANTHROPIC_API_KEYS=sk-ant-key1,sk-ant-key2

        A provider with a single key joins with that one.
        """
        provider_keys: dict[str, list[str]] = {}

        # Provider name to env var mapping
        provider_env_vars = {
            "openai": "OPENAI_API_KEYS",
            "anthropic": "ANTHROPIC_API_KEYS",
            "google": "GOOGLE_API_KEYS",
            "grok": "XAI_API_KEYS",
            "deepseek": "DEEPSEEK_API_KEYS",
            "zai": "ZHIPUAI_API_KEYS",
            "moonshot": "MOONSHOT_API_KEYS",
            "groq": "GROQ_API_KEYS",
            "mistral": "MISTRAL_API_KEYS",
            "qwen": "DASHSCOPE_API_KEYS",
        }

        # Parse multi-key env vars if provided
        for provider, env_var in provider_env_vars.items():
            raw_value = os.getenv(env_var, "")
            if raw_value:
                keys = [k.strip() for k in raw_value.split(",") if k.strip()]
                if keys:
                    provider_keys[provider] = _dedupe_preserve_order(keys)

        # A provider with one key is a list of one. Both kinds stand together: a list for
        # one provider does not take the others out.
        single_keys = {
            "openai": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
            "google": self.google_api_key,
            "grok": self.grok_api_key,
            "deepseek": self.deepseek_api_key,
            "openrouter": self.openrouter_api_key,
            "zai": self.zhipuai_api_key,
            "moonshot": self.moonshot_api_key,
            "opencode": self.opencode_api_key,
            "minimax": self.minimax_api_key,
            "groq": self.groq_api_key,
            "mistral": self.mistral_api_key,
            "qwen": self.qwen_api_key,
            "together": self.together_api_key,
            "fireworks": self.fireworks_api_key,
            "huggingface": self.huggingface_api_key,
            "nvidia": self.nvidia_api_key,
        }
        for provider, key in single_keys.items():
            if key:
                provider_keys.setdefault(provider, [key])

        self.provider_api_keys = provider_keys
        return self

    @model_validator(mode="after")
    def _validate_cors_production_safety(self) -> "AppSettings":
        """
        Validate CORS configuration for production safety.

        In production, this validator:
        - Rejects wildcard '*' origins (too permissive)
        - Rejects empty origins list (must specify allowed domains)

        This prevents accidental deployment with overly permissive CORS configuration.
        """
        environment = (self.environment or "development").strip().lower()
        cors_origins = self.cors_allow_origins or []

        if environment == "production":
            # Reject wildcard in production
            if "*" in cors_origins:
                raise ValueError(
                    "CORS_ALLOW_ORIGINS cannot contain wildcard '*' in production. "
                    "Set specific origins (e.g., 'https://yourapp.com')."
                )
            # Reject empty origins in production
            if not cors_origins:
                raise ValueError(
                    "CORS_ALLOW_ORIGINS must be set in production. "
                    "Set specific origins (e.g., 'CORS_ALLOW_ORIGINS=https://yourapp.com')."
                )

        return self

    @model_validator(mode="after")
    def _validate_jwt_secret_production_safety(self) -> "AppSettings":
        """
        Validate JWT secret key configuration for production safety.

        In production with JWT auth enabled, this validator:
        - Requires JWT_SECRET_KEY to be set
        - Rejects empty or whitespace-only secrets
        - Rejects known weak/default values

        This prevents accidental deployment with weak JWT signing keys that could
        compromise authentication security.

        Raises:
            ValueError: If JWT auth is enabled in production without a proper secret
        """
        environment = (self.environment or "development").strip().lower()
        jwt_enabled = self.auth_jwt_enabled
        jwt_secret = self.jwt_secret_key

        if jwt_enabled and environment == "production":
            # Check if secret is None or empty
            if jwt_secret is None:
                raise ValueError(
                    "JWT_SECRET_KEY must be set in production when JWT auth is enabled. "
                    "Generate a strong random key: "
                    "python -c 'import secrets; print(secrets.token_urlsafe(32))'"
                )

            # Check if secret is empty string
            if jwt_secret == "":
                raise ValueError(
                    "JWT_SECRET_KEY cannot be empty string in production. "
                    "Set a strong random key via JWT_SECRET_KEY environment variable."
                )

            # Check if secret is not just whitespace
            jwt_secret_stripped = jwt_secret.strip()
            if not jwt_secret_stripped:
                raise ValueError(
                    "JWT_SECRET_KEY cannot be whitespace-only in production. "
                    "Set a strong random key via JWT_SECRET_KEY environment variable."
                )

            # Reject known weak/default values
            weak_secrets = {
                "secret",
                "jwt-secret",
                "jwtsecret",
                "changeme",
                "change-me",
                "password",
                "test",
                "dev",
                "development",
                "default",
                "123456",
                "abcdef",
            }

            if jwt_secret_stripped.lower() in weak_secrets:
                raise ValueError(
                    f"JWT_SECRET_KEY cannot be a known weak value ('{jwt_secret_stripped}') in production. "
                    "Generate a strong random key: "
                    "python -c 'import secrets; print(secrets.token_urlsafe(32))'"
                )

            # Warn if secret is too short (less than 256 bits / 32 chars)
            if len(jwt_secret_stripped) < 32:
                import warnings

                warnings.warn(
                    f"JWT_SECRET_KEY is shorter than recommended (current: {len(jwt_secret_stripped)} chars, "
                    "recommended: 32+ chars). Consider using a longer secret for better security.",
                    stacklevel=1,
                )

        return self


def get_settings() -> AppSettings:
    """
    Get application settings.

    Returns:
        AppSettings instance
    """
    from . import settings

    return settings


def update_api_key(provider: str, api_key: str) -> None:
    """
    Update API key for a provider.

    Args:
        provider: Provider name ('openai', 'anthropic', 'google', 'grok', 'deepseek', 'zai', 'moonshot')
        api_key: API key value
    """
    from . import settings

    if provider == "openai":
        settings.openai_api_key = api_key
        os.environ["OPENAI_API_KEY"] = api_key
    elif provider == "anthropic":
        settings.anthropic_api_key = api_key
        os.environ["ANTHROPIC_API_KEY"] = api_key
    elif provider == "google":
        settings.google_api_key = api_key
        os.environ["GOOGLE_API_KEY"] = api_key
    elif provider == "grok":
        settings.grok_api_key = api_key
        os.environ["XAI_API_KEY"] = api_key
    elif provider == "deepseek":
        settings.deepseek_api_key = api_key
        os.environ["DEEPSEEK_API_KEY"] = api_key
    elif provider == "openrouter":
        settings.openrouter_api_key = api_key
        os.environ["OPENROUTER_API_KEY"] = api_key
    elif provider == "minimax":
        settings.minimax_api_key = api_key
        os.environ["MINIMAX_API_KEY"] = api_key
    elif provider == "zai":
        settings.zhipuai_api_key = api_key
        os.environ["ZHIPUAI_API_KEY"] = api_key
    elif provider == "moonshot":
        settings.moonshot_api_key = api_key
        os.environ["MOONSHOT_API_KEY"] = api_key
    elif provider == "groq":
        settings.groq_api_key = api_key
        os.environ["GROQ_API_KEY"] = api_key
    elif provider == "mistral":
        settings.mistral_api_key = api_key
        os.environ["MISTRAL_API_KEY"] = api_key
    elif provider == "qwen":
        settings.qwen_api_key = api_key
        os.environ["DASHSCOPE_API_KEY"] = api_key
    elif provider == "opencode":
        settings.opencode_api_key = api_key
        os.environ["OPENCODE_API_KEY"] = api_key
    elif provider == "together":
        settings.together_api_key = api_key
        os.environ["TOGETHER_API_KEY"] = api_key
    elif provider == "fireworks":
        settings.fireworks_api_key = api_key
        os.environ["FIREWORKS_API_KEY"] = api_key
    elif provider == "huggingface":
        settings.huggingface_api_key = api_key
        os.environ["HUGGINGFACE_API_KEY"] = api_key
    elif provider == "nvidia":
        settings.nvidia_api_key = api_key
        os.environ["NVIDIA_API_KEY"] = api_key

    # Clear the provider and the LLM caches so the new key takes effect
    from api.dependencies import clear_llm_cache

    clear_llm_cache()
    return None
