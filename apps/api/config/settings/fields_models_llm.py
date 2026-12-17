"""The model defaults, the free tier and the demo modes."""

import os
from typing import Optional

from pydantic import BaseModel, Field

from ._helpers import _demo_env_flag, _parse_csv_list


class ModelLlmFields(BaseModel):
    # Model Defaults
    default_provider: str = Field(
        default_factory=lambda: os.getenv("DEFAULT_PROVIDER", "openai").strip() or "openai",
        description="Default LLM provider",
    )
    default_model: Optional[str] = Field(
        default_factory=lambda: os.getenv("DEFAULT_MODEL") or None,
        description="Default model ID (overrides provider default)",
    )
    default_temperature: float = 0.0
    default_max_tokens: int = 4096
    default_k_results: int = 5

    # Free Tier LLM Configuration (Task #89)
    free_tier_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("FREE_TIER_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable free LLM tier for unauthenticated/demo users",
    )
    free_tier_hourly_limit: int = Field(
        default_factory=lambda: int(os.getenv("FREE_TIER_HOURLY_LIMIT", "20")),
        description="Max LLM requests per hour for free tier users",
    )
    free_tier_daily_limit: int = Field(
        default_factory=lambda: int(os.getenv("FREE_TIER_DAILY_LIMIT", "200")),
        description="Max LLM requests per day for free tier users",
    )
    demo_llm_daily_budget: int = Field(
        default_factory=lambda: int(os.getenv("DEMO_LLM_DAILY_BUDGET", "300")),
        description=(
            "Max anonymous LLM requests per day across ALL visitors "
            "(0 = unlimited). Over it the demo answers 429 instead of spending the key."
        ),
    )
    free_tier_provider_cascade: list[str] = Field(
        default_factory=lambda: _parse_csv_list(
            os.getenv("FREE_TIER_PROVIDER_CASCADE", "minimax,groq,google,ollama,openrouter")
        ),
        description="Provider cascade order for free tier (comma-separated)",
    )
    free_tier_default_model: str = Field(
        default_factory=lambda: os.getenv(
            "FREE_TIER_DEFAULT_MODEL",
            "nvidia/nemotron-3-super-120b-a12b:free",
        ),
        description="Default model for free tier (OpenRouter free model ID)",
    )
    free_tier_groq_model: str = Field(
        default_factory=lambda: os.getenv("FREE_TIER_GROQ_MODEL", "openai/gpt-oss-20b"),
        description="The model the free tier answers with on Groq's LPU",
    )

    # Demo Mode
    demo_mode: bool = Field(
        default_factory=lambda: (
            os.getenv("DEMO_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable demo mode: bypasses auth, returns mock LLM responses",
    )

    # The demo was one flag for four different things: the seeded catalogue,
    # the canned LLM, the fake API key and the synthetic user. A deployment
    # that wants a real catalogue and a real model - and a real sign-in -
    # could not ask for one without the others. Each flag below follows
    # DEMO_MODE unless it is set on its own, so an existing deployment keeps
    # behaving exactly as it does today.
    demo_data_mode: bool = Field(
        default_factory=lambda: _demo_env_flag("DEMO_DATA_MODE"),
        description="Seed the demo catalogue at start-up (follows DEMO_MODE)",
    )
    demo_llm_mode: bool = Field(
        default_factory=lambda: _demo_env_flag("DEMO_LLM_MODE"),
        description="Answer with the canned local model instead of a provider (follows DEMO_MODE)",
    )
    demo_api_key_bypass: bool = Field(
        default_factory=lambda: _demo_env_flag("DEMO_API_KEY_BYPASS"),
        description="Accept the demo API key on public endpoints (follows DEMO_MODE)",
    )
    demo_user_bypass: bool = Field(
        default_factory=lambda: _demo_env_flag("DEMO_USER_BYPASS"),
        description="Answer an anonymous request with the synthetic demo user (follows DEMO_MODE)",
    )
