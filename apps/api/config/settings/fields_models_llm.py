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

    # Free Tier LLM Configuration
    free_tier_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("FREE_TIER_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable free LLM tier for unauthenticated/demo users",
    )
    free_tier_hourly_limit: int = Field(
        default_factory=lambda: int(os.getenv("FREE_TIER_HOURLY_LIMIT", "20")),
        description="Max LLM requests per hour for one anonymous visitor (0 = unlimited)",
    )
    free_tier_daily_limit: int = Field(
        default_factory=lambda: int(os.getenv("FREE_TIER_DAILY_LIMIT", "200")),
        description="Max LLM requests per day for one anonymous visitor (0 = unlimited)",
    )
    demo_llm_daily_budget: int = Field(
        default_factory=lambda: int(os.getenv("DEMO_LLM_DAILY_BUDGET", "1000")),
        description=(
            "Max model answers per day an open deployment pays for, across all callers "
            "(0 = unlimited). Over it the assistant says so and asks for the visitor's own key."
        ),
    )
    free_tier_provider_cascade: list[str] = Field(
        default_factory=lambda: _parse_csv_list(
            os.getenv("FREE_TIER_PROVIDER_CASCADE", "minimax,groq,ollama,openrouter")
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

    own_model_keys_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("OWN_MODEL_KEYS_ENABLED", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        description=(
            "Let a visitor answer with their own provider key. The key comes with the "
            "request and is kept nowhere on the server."
        ),
    )
    # A fixed reply instead of a model, for the automated tests. It follows no
    # other flag: a demo that could turn it on by itself would show visitors a
    # prepared text as an answer.
    llm_test_double: bool = Field(
        default_factory=lambda: (
            os.getenv("LLM_TEST_DOUBLE", "false").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Automated tests only: every answer is one fixed sentence",
    )

    # Demo Mode
    demo_mode: bool = Field(
        default_factory=lambda: (
            os.getenv("DEMO_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
        ),
        description="Enable demo mode: the seeded catalogue, the open API and the demo user",
    )

    # The demo was one flag for different things: the seeded catalogue, the
    # fake API key and the synthetic user. A deployment that wants a real
    # catalogue and a real sign-in could not ask for one without the others. Each flag below follows
    # DEMO_MODE unless it is set on its own, so an existing deployment keeps
    # behaving exactly as it does today.
    demo_data_mode: bool = Field(
        default_factory=lambda: _demo_env_flag("DEMO_DATA_MODE"),
        description="Seed the demo catalogue at start-up (follows DEMO_MODE)",
    )
    demo_api_key_bypass: bool = Field(
        default_factory=lambda: _demo_env_flag("DEMO_API_KEY_BYPASS"),
        description="Accept the demo API key on public endpoints (follows DEMO_MODE)",
    )
    demo_user_bypass: bool = Field(
        default_factory=lambda: _demo_env_flag("DEMO_USER_BYPASS"),
        description="Answer an anonymous request with the synthetic demo user (follows DEMO_MODE)",
    )
