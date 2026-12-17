"""
API Key Validation Utility.

Provides functionality to validate API keys for different providers
by making test requests to their APIs.

Five providers speak a protocol of their own and are checked against their
own API. The rest speak the OpenAI protocol and are checked by ONE generic
validator against the provider's own base URL - the shape DeepSeek's check
already uses. The list of providers comes from the factory registry, so a
provider added there is validatable without a change here.
"""

from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class ValidationResult:
    """Result of API key validation."""

    is_valid: bool
    provider: str
    message: str
    error_details: Optional[str] = None


def _base_url_for(provider: str) -> Optional[str]:
    """The base URL the provider itself uses.

    The provider owns its endpoint - it is in the provider's own config, or
    in the provider's own module constant for the two that keep it there.
    There is no second copy of the URLs in this file.
    """
    try:
        from models.provider_factory import _PROVIDER_MODULES, ModelProviderFactory

        base_url = ModelProviderFactory.get_provider(provider).config.get("base_url")
        if base_url:
            return str(base_url)

        module_path = _PROVIDER_MODULES.get(provider)
        if not module_path:
            return None
        import importlib

        module = importlib.import_module(module_path)
        constant = getattr(module, f"{provider.upper()}_BASE_URL", None)
        return str(constant) if constant else None
    except Exception:  # noqa: BLE001 - a provider without an endpoint cannot be probed
        return None


class APIKeyValidator:
    """Utility class for validating API keys across different providers."""

    # The providers whose protocol is not the OpenAI one: each is checked
    # against its own API, with its own request shape. The value is the name
    # of the method that checks it.
    PROTOCOL_VALIDATORS: dict[str, str] = {
        "openai": "validate_openai",
        "anthropic": "validate_anthropic",
        "google": "validate_google",
        "grok": "validate_grok",
        "deepseek": "validate_deepseek",
    }

    @staticmethod
    def validate_openai(api_key: str) -> ValidationResult:
        """
        Validate OpenAI API key by making a test request.

        Args:
            api_key: OpenAI API key to validate

        Returns:
            ValidationResult with validation status and message
        """
        try:
            import openai

            client = openai.OpenAI(api_key=api_key)
            # Make a minimal test request
            client.models.list()

            return ValidationResult(is_valid=True, provider="OpenAI", message="API key is valid")
        except Exception as e:
            error_msg = str(e)
            if "authentication" in error_msg.lower() or "api_key" in error_msg.lower():
                return ValidationResult(
                    is_valid=False,
                    provider="OpenAI",
                    message="Invalid API key",
                    error_details=error_msg,
                )
            else:
                return ValidationResult(
                    is_valid=False,
                    provider="OpenAI",
                    message="Validation error",
                    error_details=error_msg,
                )

    @staticmethod
    def validate_anthropic(api_key: str) -> ValidationResult:
        """
        Validate Anthropic API key by making a test request.

        Args:
            api_key: Anthropic API key to validate

        Returns:
            ValidationResult with validation status and message
        """
        try:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
            # Make a minimal test request - list models or minimal completion
            # Anthropic doesn't have a models.list endpoint, so we'll try a minimal message
            client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=1,
                messages=[{"role": "user", "content": "hi"}],
            )

            return ValidationResult(is_valid=True, provider="Anthropic", message="API key is valid")
        except Exception as e:
            error_msg = str(e)
            if (
                "authentication" in error_msg.lower()
                or "api_key" in error_msg.lower()
                or "401" in error_msg
            ):
                return ValidationResult(
                    is_valid=False,
                    provider="Anthropic",
                    message="Invalid API key",
                    error_details=error_msg,
                )
            else:
                return ValidationResult(
                    is_valid=False,
                    provider="Anthropic",
                    message="Validation error",
                    error_details=error_msg,
                )

    @staticmethod
    def validate_google(api_key: str) -> ValidationResult:
        """
        Validate Google (Gemini) API key by making a test request.

        Args:
            api_key: Google API key to validate

        Returns:
            ValidationResult with validation status and message
        """
        try:
            import google.generativeai as genai

            genai.configure(api_key=api_key)
            # List available models as a test
            list(genai.list_models())

            return ValidationResult(is_valid=True, provider="Google", message="API key is valid")
        except Exception as e:
            error_msg = str(e)
            if (
                "api key" in error_msg.lower()
                or "authentication" in error_msg.lower()
                or "401" in error_msg
                or "403" in error_msg
            ):
                return ValidationResult(
                    is_valid=False,
                    provider="Google",
                    message="Invalid API key",
                    error_details=error_msg,
                )
            else:
                return ValidationResult(
                    is_valid=False,
                    provider="Google",
                    message="Validation error",
                    error_details=error_msg,
                )

    @staticmethod
    def validate_grok(api_key: str) -> ValidationResult:
        """
        Validate Grok (xAI) API key by making a test request.

        Args:
            api_key: Grok API key to validate

        Returns:
            ValidationResult with validation status and message
        """
        try:
            import requests

            # Grok uses OpenAI-compatible API
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

            # Test request to list models
            response = requests.get("https://api.x.ai/v1/models", headers=headers, timeout=10)

            if response.status_code == 200:
                return ValidationResult(is_valid=True, provider="Grok", message="API key is valid")
            elif response.status_code in [401, 403]:
                return ValidationResult(
                    is_valid=False,
                    provider="Grok",
                    message="Invalid API key",
                    error_details=f"HTTP {response.status_code}",
                )
            else:
                return ValidationResult(
                    is_valid=False,
                    provider="Grok",
                    message="Validation error",
                    error_details=f"HTTP {response.status_code}",
                )
        except Exception as e:
            return ValidationResult(
                is_valid=False, provider="Grok", message="Validation error", error_details=str(e)
            )

    @staticmethod
    def validate_deepseek(api_key: str) -> ValidationResult:
        """
        Validate DeepSeek API key by making a test request.

        Args:
            api_key: DeepSeek API key to validate

        Returns:
            ValidationResult with validation status and message
        """
        try:
            import requests

            # DeepSeek uses OpenAI-compatible API
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

            # Test request to list models
            response = requests.get(
                "https://api.deepseek.com/v1/models", headers=headers, timeout=10
            )

            if response.status_code == 200:
                return ValidationResult(
                    is_valid=True, provider="DeepSeek", message="API key is valid"
                )
            elif response.status_code in [401, 403]:
                return ValidationResult(
                    is_valid=False,
                    provider="DeepSeek",
                    message="Invalid API key",
                    error_details=f"HTTP {response.status_code}",
                )
            else:
                return ValidationResult(
                    is_valid=False,
                    provider="DeepSeek",
                    message="Validation error",
                    error_details=f"HTTP {response.status_code}",
                )
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                provider="DeepSeek",
                message="Validation error",
                error_details=str(e),
            )

    @staticmethod
    def validate_openai_compatible(provider: str, api_key: str) -> ValidationResult:
        """Check a key against an OpenAI-compatible endpoint.

        The shape is the one DeepSeek's own check uses: list the models of
        the provider's base URL with the key. A key the provider accepts
        answers 200; one it refuses answers 401 or 403. The endpoint is the
        provider's own - this file carries no URL of its own.

        The key is never printed and never logged.
        """
        base_url = _base_url_for(provider)
        if not base_url:
            return ValidationResult(
                is_valid=False,
                provider=provider,
                message="Validation error",
                error_details=f"No base URL for provider: {provider}",
            )

        try:
            import httpx

            headers = {"Authorization": f"Bearer {api_key}"}
            response = httpx.get(f"{base_url.rstrip('/')}/models", headers=headers, timeout=10.0)

            if response.status_code == 200:
                return ValidationResult(
                    is_valid=True, provider=provider, message="API key is valid"
                )
            if response.status_code in (401, 403):
                return ValidationResult(
                    is_valid=False,
                    provider=provider,
                    message="Invalid API key",
                    error_details=f"HTTP {response.status_code}",
                )
            return ValidationResult(
                is_valid=False,
                provider=provider,
                message="Validation error",
                error_details=f"HTTP {response.status_code}",
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                provider=provider,
                message="Validation error",
                error_details=str(e),
            )

    @classmethod
    def generic_providers(cls) -> tuple[str, ...]:
        """The registered providers that speak the OpenAI protocol.

        Ollama and the generic local runtime are local and need no key; the
        five providers whose protocol differs have their own check; the rest
        are checked by the generic one.
        """
        try:
            from models.provider_factory import _PROVIDER_MODULES
        except Exception:  # noqa: BLE001 - the factory is optional at import time
            return ()

        keyless = {"ollama", "local"}
        return tuple(
            slug
            for slug in _PROVIDER_MODULES
            if slug not in cls.PROTOCOL_VALIDATORS and slug not in keyless
        )

    @classmethod
    def validate_key(cls, provider: str, api_key: str) -> ValidationResult:
        """
        Validate API key for any provider.

        Args:
            provider: Provider name (openai, anthropic, google, grok, deepseek
                and every other registered provider)
            api_key: API key to validate

        Returns:
            ValidationResult with validation status and message
        """
        slug = provider.lower()

        method_name = cls.PROTOCOL_VALIDATORS.get(slug)
        if method_name:
            validator: Callable[[str], ValidationResult] = getattr(cls, method_name)
            return validator(api_key)

        if slug in cls.generic_providers():
            return cls.validate_openai_compatible(slug, api_key)

        return ValidationResult(
            is_valid=False,
            provider=provider,
            message="Unknown provider",
            error_details=f"No validator for provider: {provider}",
        )
