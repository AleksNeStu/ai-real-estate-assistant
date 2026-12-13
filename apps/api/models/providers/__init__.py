"""
Model providers package.

This package contains implementations for different LLM providers.

Every provider the factory registry holds is exported here, so the package
is a complete roster rather than a partial copy of it. The registry stays
the source of truth; the drift guard
(``apps/api/tests/unit/models/test_provider_catalogue.py``) holds this list
to it.
"""

from .anthropic import AnthropicProvider
from .base import (
    LocalModelProvider,
    ModelCapability,
    ModelInfo,
    ModelProvider,
    PricingInfo,
    RemoteModelProvider,
)
from .deepseek import DeepSeekProvider
from .fireworks import FireworksProvider
from .google import GoogleProvider
from .grok import GrokProvider
from .groq import GroqProvider
from .huggingface import HuggingFaceProvider
from .local import LocalProvider
from .minimax import MiniMaxProvider
from .mistral import MistralProvider
from .moonshot import MoonshotProvider
from .nvidia import NvidiaProvider
from .ollama import OllamaProvider
from .openai import OpenAIProvider
from .opencode import OpenCodeProvider
from .openrouter import OpenRouterProvider
from .qwen import QwenProvider
from .together import TogetherProvider
from .zai import ZaiProvider

__all__ = [
    "ModelProvider",
    "LocalModelProvider",
    "RemoteModelProvider",
    "ModelInfo",
    "ModelCapability",
    "PricingInfo",
    "OpenAIProvider",
    "OpenRouterProvider",
    "AnthropicProvider",
    "GoogleProvider",
    "GrokProvider",
    "DeepSeekProvider",
    "GroqProvider",
    "MistralProvider",
    "QwenProvider",
    "ZaiProvider",
    "MoonshotProvider",
    "OpenCodeProvider",
    "LocalProvider",
    "OllamaProvider",
    "TogetherProvider",
    "FireworksProvider",
    "HuggingFaceProvider",
    "MiniMaxProvider",
    "NvidiaProvider",
]
