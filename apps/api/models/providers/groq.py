"""Groq model provider — ultra-fast LPU inference via OpenAI-compatible API.

Two things make it more than a thin wrapper over ``ChatOpenAI``:

* the curated model list carries the models Groq serves **today**. The Llama
  models this provider used to advertise are gone from the API, and a
  provider that lists a model the API refuses builds nothing: the demo's free
  tier picked a model that cannot answer, and the fallback that was supposed
  to carry it carried nothing;
* the list is **updatable without a code change** — ``GROQ_MODELS`` (a
  comma-separated list of model ids) is appended to the curated list, the same
  shape as ``MINIMAX_MODELS``.
"""

import os
from typing import Any, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from .base import (
    ModelCapability,
    ModelInfo,
    RemoteModelProvider,
)

GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# The model the free tier answers with. It is one of the models the API
# serves, and it answers inside the cascade's token budget.
DEFAULT_MODEL = "openai/gpt-oss-20b"


class GroqProvider(RemoteModelProvider):
    """Groq model provider using OpenAI-compatible API."""

    @property
    def name(self) -> str:
        return "groq"

    @property
    def display_name(self) -> str:
        return "Groq"

    def __init__(self, config: Optional[dict[str, Any]] = None):
        super().__init__(config)
        if "api_key" not in self.config:
            self.config["api_key"] = os.getenv("GROQ_API_KEY")
        if "base_url" not in self.config:
            self.config["base_url"] = os.getenv("GROQ_BASE_URL") or GROQ_BASE_URL

    def list_models(self) -> List[ModelInfo]:
        """The models Groq serves today, plus any the deployment adds.

        The ids are the ones the API's own model list carries. The context
        window and the price of each are not published with them, so they are
        left unstated rather than guessed.
        """
        models: List[ModelInfo] = [
            ModelInfo(
                id="openai/gpt-oss-20b",
                display_name="GPT-OSS 20B",
                provider_name=self.display_name,
                context_window=0,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.JSON_MODE,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="OpenAI's open-weight reasoning model on Groq's LPU",
                recommended_for=["demo", "chat", "tools"],
            ),
            ModelInfo(
                id="openai/gpt-oss-120b",
                display_name="GPT-OSS 120B",
                provider_name=self.display_name,
                context_window=0,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.JSON_MODE,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="The larger GPT-OSS — stronger reasoning, slower",
                recommended_for=["analysis", "tools"],
            ),
            ModelInfo(
                id="qwen/qwen3.6-27b",
                display_name="Qwen 3.6 27B",
                provider_name=self.display_name,
                context_window=0,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="Alibaba's Qwen 3.6 on Groq's LPU",
                recommended_for=["demo", "chat", "multilingual"],
            ),
            ModelInfo(
                id="qwen/qwen3.8-27b",
                display_name="Qwen 3.8 27B",
                provider_name=self.display_name,
                context_window=0,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="Alibaba's Qwen 3.8 on Groq's LPU",
                recommended_for=["demo", "chat", "multilingual"],
            ),
        ]

        known = {model.id for model in models}
        for model_id in _configured_model_ids():
            if model_id in known:
                continue
            models.append(
                ModelInfo(
                    id=model_id,
                    display_name=model_id,
                    provider_name=self.display_name,
                    context_window=0,
                    pricing=None,
                    capabilities=[
                        ModelCapability.STREAMING,
                        ModelCapability.FUNCTION_CALLING,
                        ModelCapability.SYSTEM_MESSAGES,
                    ],
                    description="Configured through GROQ_MODELS",
                    recommended_for=["demo", "chat"],
                )
            )

        return models

    def create_model(
        self,
        model_id: str,
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
        streaming: bool = True,
        request_timeout: Optional[float] = None,
        **kwargs: Any,
    ) -> BaseChatModel:
        model_info = self.get_model_info(model_id)
        if not model_info:
            available = [m.id for m in self.list_models()]
            raise ValueError(f"Model '{model_id}' not available. Available: {', '.join(available)}")

        api_key = self.get_api_key()
        if not api_key:
            raise RuntimeError("Groq API key required. Set GROQ_API_KEY environment variable.")

        timeout = request_timeout
        if timeout is None:
            timeout = self.config.get("request_timeout")
        if timeout is None:
            from config.settings import get_settings

            timeout = get_settings().llm_request_timeout_seconds

        llm = ChatOpenAI(
            model=model_id,
            temperature=temperature,
            streaming=streaming,
            api_key=SecretStr(api_key),
            base_url=self.config.get("base_url", "https://api.groq.com/openai/v1"),
            request_timeout=timeout,  # type: ignore[call-arg]
            **kwargs,
        )
        if max_tokens is not None:
            llm.max_tokens = max_tokens
        return llm

    def validate_connection(self) -> tuple[bool, Optional[str]]:
        api_key = self.get_api_key()
        if not api_key:
            return False, "API key not provided"
        try:
            self.create_model(DEFAULT_MODEL)
            return True, None
        except Exception as e:
            return False, f"Connection failed: {str(e)}"


def _configured_model_ids() -> List[str]:
    """The model ids the deployment adds through ``GROQ_MODELS``."""
    raw = os.getenv("GROQ_MODELS") or ""
    return [part.strip() for part in raw.split(",") if part.strip()]
