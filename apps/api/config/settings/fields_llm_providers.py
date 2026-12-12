"""The LLM providers the deployment may answer with, and their failover rules."""

import os
from typing import Optional

from pydantic import BaseModel, Field

from ._helpers import _parse_csv_list


class LlmProviderFields(BaseModel):
    # API Keys (loaded from environment)
    openai_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("OPENAI_API_KEY"))
    anthropic_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY"))
    google_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("GOOGLE_API_KEY"))
    grok_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("XAI_API_KEY"))
    deepseek_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("DEEPSEEK_API_KEY"))
    openrouter_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("OPENROUTER_API_KEY"),
        description="OpenRouter API key - unified access to 400+ models including free ones",
    )
    minimax_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("REALT_MINIMAX_API_KEY") or os.getenv("MINIMAX_API_KEY"),
        description=(
            "MiniMax API key - OpenAI-compatible endpoint, the demo's primary model. "
            "REALT_MINIMAX_API_KEY wins over the workstation-wide MINIMAX_API_KEY, so a "
            "developer's own MiniMax account does not shadow the deployment's key."
        ),
    )
    minimax_base_url: Optional[str] = Field(
        default_factory=lambda: os.getenv("MINIMAX_BASE_URL") or "https://api.minimax.io/v1",
        description="MiniMax OpenAI-compatible base URL",
    )
    minimax_default_model: str = Field(
        default_factory=lambda: os.getenv("MINIMAX_DEFAULT_MODEL") or "MiniMax-M3.1-Flash",
        description="The MiniMax model the demo answers with",
    )
    minimax_reasoning_effort: Optional[str] = Field(
        default_factory=lambda: os.getenv("MINIMAX_REASONING_EFFORT") or None,
        description=(
            "How hard the model thinks: minimal, low, medium, high, xhigh or max. "
            "M3.1 Flash always reasons and reasons at 'max' when the parameter is "
            "omitted - the deepest setting costs the most tokens for the least "
            "extra value in a demo that answers from a catalogue. Set it to 'low' "
            "to keep the answers and drop the reasoning."
        ),
    )
    default_currency: str = Field(
        default_factory=lambda: os.getenv("DEFAULT_CURRENCY") or "PLN",
        description=(
            "The currency of the listings a deployment carries. A price without a "
            "currency of its own is read in this one."
        ),
    )
    zhipuai_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("ZHIPUAI_API_KEY") or os.getenv("ZAI_API_KEY"),
        description="Zhipu AI API key - Chinese LLM provider with free tier (glm-4.7-flash)",
    )
    moonshot_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("MOONSHOT_API_KEY"),
        description="Moonshot AI (Kimi) API key - Chinese LLM provider with long context",
    )
    groq_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("GROQ_API_KEY"),
        description="Groq API key - ultra-fast LPU inference",
    )
    mistral_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("MISTRAL_API_KEY"),
        description="Mistral API key - EU-hosted open-weight models",
    )
    qwen_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("DASHSCOPE_API_KEY"),
        description="DashScope API key - Qwen models via Alibaba Cloud",
    )
    opencode_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("OPENCODE_API_KEY"),
        description="OpenCode Go API key - curated open coding models",
    )
    together_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("TOGETHER_API_KEY"),
        description="Together AI API key - 200+ open-source models via OpenAI-compat API",
    )
    fireworks_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("FIREWORKS_API_KEY"),
        description="Fireworks AI API key - sub-200ms TTFT on open-source models",
    )
    huggingface_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("HUGGINGFACE_API_KEY"),
        description="HuggingFace Inference Router API key - 100k+ community models",
    )
    nvidia_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("NVIDIA_API_KEY"),
        description=(
            "NVIDIA NIM API key - OpenAI-compatible endpoint serving Nemotron, GLM and "
            "other models. The free grant is TRIAL CREDITS, not an unlimited tier, so "
            "this provider stays out of the demo's free cascade."
        ),
    )

    # Multi-Provider Failover Configuration
    provider_api_keys: dict[str, list[str]] = Field(
        default_factory=dict,
        description='Multiple API keys per provider for failover. Format: {"openai": ["key1", "key2"]}',
    )
    key_rotation_strategy: str = Field(
        default_factory=lambda: os.getenv("KEY_ROTATION_STRATEGY", "round-robin"),
        description="Key rotation strategy: round-robin, random, or priority",
    )
    key_failure_threshold: int = Field(
        default_factory=lambda: int(os.getenv("KEY_FAILURE_THRESHOLD", "5")),
        description="Number of failures before switching to next key",
    )
    enable_multi_key_fallback: bool = Field(
        default_factory=lambda: (
            os.getenv("ENABLE_MULTI_KEY_FALLBACK", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description="Enable multi-key and multi-provider failover",
    )
    provider_priority_order: list[str] = Field(
        default_factory=lambda: _parse_csv_list(os.getenv("PROVIDER_PRIORITY_ORDER", "")),
        description="Provider fallback order (e.g., openai,anthropic,google)",
    )

    # Google Routes API for commute time analysis (TASK-021)
    google_routes_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("GOOGLE_ROUTES_API_KEY"),
        description="API key for Google Routes API (commute time calculations)",
    )
    google_routes_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("GOOGLE_ROUTES_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable Google Routes API for commute time analysis",
    )
