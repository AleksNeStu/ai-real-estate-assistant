"""NVIDIA NIM model provider — OpenAI-compatible inference on NVIDIA's hosted catalogue.

NVIDIA's NIM endpoint speaks the OpenAI-compatible protocol, so this provider is
a thin wrapper over ``ChatOpenAI`` with a different base URL and key — the same
shape as OpenRouter, Groq and MiniMax.

Three things make it more than a copy of that shape:

* the model list names the models the endpoint serves **today**. The catalogue
  turns over weekly, so a provider that lists a model the endpoint refuses
  builds nothing — the same failure the Groq provider was rewritten for. The
  list is measured against the endpoint's own catalogue first —
  ``GET https://integrate.api.nvidia.com/v1/models`` answers 200 without a key
  and lists the ids the service serves (measured 2026-12-11) — and against the
  vendor's own model pages for the context windows;
* the list is **updatable without a code change** — ``NVIDIA_MODELS`` (a
  comma-separated list of model ids) is appended to the curated list, the same
  shape as ``GROQ_MODELS`` and ``MINIMAX_MODELS``;
* the reasoning models get their thinking switched off by default. The Nemotron
  line reasons first and answers second, and both share one ``max_tokens``
  budget: with thinking on, a request whose budget is 4096 tokens can spend all
  of it on the trace and return no answer at all. The vendor's own guide says
  to pass ``chat_template_kwargs: {"enable_thinking": false}`` for concise and
  structured requests, and to raise ``max_tokens`` when reasoning is wanted.
  This provider's default is the concise one, because that is what an assistant
  that must answer is.

The base URL is a deployment variable (``NVIDIA_BASE_URL``), so a self-hosted
NIM container answers through the same code as the hosted endpoint.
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

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"

# The model the provider answers with when the deployment names none. It is
# text-only (the "VL" line takes images), it carries the reasoning parser, and
# it is the one the vendor's own documentation walks through — so a model id
# that works there works here.
DEFAULT_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"

# The models whose reasoning trace would eat the answer's token budget. The
# thinking flag is only sent to these: the flag is a Nemotron chat-template
# parameter, and sending it to a model whose template does not know it is a
# request the endpoint may refuse.
_REASONING_MODEL_PREFIX = "nvidia/nemotron"


class NvidiaProvider(RemoteModelProvider):
    """NVIDIA NIM model provider using the OpenAI-compatible API."""

    @property
    def name(self) -> str:
        return "nvidia"

    @property
    def display_name(self) -> str:
        return "NVIDIA NIM"

    def __init__(self, config: Optional[dict[str, Any]] = None):
        super().__init__(config)
        if "api_key" not in self.config:
            self.config["api_key"] = os.getenv("NVIDIA_API_KEY")
        if "base_url" not in self.config:
            self.config["base_url"] = os.getenv("NVIDIA_BASE_URL") or NVIDIA_BASE_URL

    def list_models(self) -> List[ModelInfo]:
        """The models the endpoint serves today, plus any the deployment adds.

        The ids are the ones the vendor's model pages carry. The context
        window and the price of each are published only for some of them, so
        they are left unstated rather than guessed.
        """
        models: List[ModelInfo] = [
            ModelInfo(
                id="nvidia/nemotron-3.5-lightning-30b-a3b",
                display_name="Nemotron 3.5 Lightning 30B A3B",
                provider_name=self.display_name,
                context_window=262144,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.JSON_MODE,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="NVIDIA's text-only reasoning model on NIM — 256K context",
                recommended_for=["demo", "chat", "tools", "analysis"],
            ),
            ModelInfo(
                id="nvidia/nemotron-3.5-bolt-e4b",
                display_name="Nemotron 3.5 Bolt E4B",
                provider_name=self.display_name,
                context_window=0,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.JSON_MODE,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="Compact reasoning model for tool calling and agentic chat",
                recommended_for=["demo", "chat", "tools"],
            ),
            ModelInfo(
                id="nvidia/nemotron-3.5-super-vl-120b-a12b",
                display_name="Nemotron 3.5 Super VL 120B A12B",
                provider_name=self.display_name,
                context_window=0,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.JSON_MODE,
                    ModelCapability.SYSTEM_MESSAGES,
                    ModelCapability.VISION,
                ],
                description="NVIDIA's frontier multimodal reasoning model on NIM",
                recommended_for=["analysis", "tools", "vision"],
            ),
            ModelInfo(
                id="nvidia/nemotron-3-ultra-550b-a55b",
                display_name="Nemotron 3 Ultra 550B A55B",
                provider_name=self.display_name,
                context_window=1048576,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.JSON_MODE,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="Open hybrid Mamba-Transformer MoE with 1M context",
                recommended_for=["analysis", "tools", "long context"],
            ),
            ModelInfo(
                id="z-ai/glm-5.3-flash",
                display_name="GLM 5.3 Flash",
                provider_name=self.display_name,
                context_window=0,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.JSON_MODE,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="Z.ai's multimodal MoE served by NVIDIA NIM",
                recommended_for=["chat", "tools", "multilingual"],
            ),
            ModelInfo(
                id="minimaxai/minimax-m3.1-flash",
                display_name="MiniMax M3.1 Flash",
                provider_name=self.display_name,
                context_window=0,
                pricing=None,
                capabilities=[
                    ModelCapability.STREAMING,
                    ModelCapability.FUNCTION_CALLING,
                    ModelCapability.SYSTEM_MESSAGES,
                ],
                description="MiniMax M3.1 Flash served by NVIDIA NIM",
                recommended_for=["chat", "tools", "multilingual"],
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
                    description="Configured through NVIDIA_MODELS",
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
        """Create an NVIDIA NIM model instance via the OpenAI-compatible API."""
        model_info = self.get_model_info(model_id)
        if not model_info:
            available = ", ".join(m.id for m in self.list_models())
            raise ValueError(f"Model '{model_id}' not available. Available: {available}")

        api_key = self.get_api_key()
        if not api_key:
            raise RuntimeError("NVIDIA API key required. Set NVIDIA_API_KEY environment variable.")

        timeout = request_timeout
        if timeout is None:
            timeout = self.config.get("request_timeout")
        if timeout is None:
            from config.settings import get_settings

            timeout = get_settings().llm_request_timeout_seconds

        if _is_reasoning_model(model_id):
            # The trace and the answer share one budget. Thinking off is what
            # leaves the budget for the answer; the deployment can turn it back
            # on per model through NVIDIA_ENABLE_THINKING.
            extra_body = dict(kwargs.pop("extra_body", None) or {})
            chat_template_kwargs = dict(extra_body.get("chat_template_kwargs") or {})
            chat_template_kwargs.setdefault("enable_thinking", _thinking_enabled())
            extra_body["chat_template_kwargs"] = chat_template_kwargs
            kwargs["extra_body"] = extra_body

        llm = ChatOpenAI(
            model=model_id,
            temperature=temperature,
            streaming=streaming,
            api_key=SecretStr(api_key),
            base_url=self.config.get("base_url") or NVIDIA_BASE_URL,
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


def _is_reasoning_model(model_id: str) -> bool:
    """Whether the model reasons before it answers."""
    return model_id.startswith(_REASONING_MODEL_PREFIX)


def _thinking_enabled() -> bool:
    """Whether the deployment wants the reasoning trace on.

    Off by default: the trace and the answer share one ``max_tokens`` budget,
    and a deployment that never raises ``max_tokens`` gets no answer at all
    when the trace takes the budget first.
    """
    raw = (os.getenv("NVIDIA_ENABLE_THINKING") or "").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _configured_model_ids() -> List[str]:
    """The model ids the deployment adds through ``NVIDIA_MODELS``."""
    raw = os.getenv("NVIDIA_MODELS") or ""
    return [part.strip() for part in raw.split(",") if part.strip()]
