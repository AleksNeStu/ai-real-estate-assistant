"""
Model Preference Service (Task #87).

This service provides:
- CRUD operations for task-specific model preferences
- System default model configurations
- Model capability validation
- Cost estimation utilities
"""

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security_utils import sanitize_for_log
from db.models import TASK_TYPES, TaskModelPreference

logger = logging.getLogger(__name__)


# System default models per task type
# All models use OpenRouter free tier — $0 cost, production quality.
# Override per-task via user preferences or request parameters.
SYSTEM_DEFAULTS: dict[str, dict[str, Any]] = {
    "chat": {
        "provider": "openrouter",
        "model_name": "nvidia/nemotron-3-super-120b-a12b:free",
        "description": "Nemotron 3 Super 120B — best free model, function calling, 262K ctx",
        "cost_per_1m_input_tokens": 0.0,
        "cost_per_1m_output_tokens": 0.0,
    },
    "search": {
        "provider": "openrouter",
        "model_name": "nvidia/nemotron-3-super-120b-a12b:free",
        "description": "Nemotron 3 Super 120B — fast search query processing",
        "cost_per_1m_input_tokens": 0.0,
        "cost_per_1m_output_tokens": 0.0,
    },
    "tools": {
        "provider": "openrouter",
        "model_name": "nvidia/nemotron-3-super-120b-a12b:free",
        "description": "Nemotron 3 Super 120B — tool execution with function calling",
        "cost_per_1m_input_tokens": 0.0,
        "cost_per_1m_output_tokens": 0.0,
    },
    "analysis": {
        "provider": "openrouter",
        "model_name": "nvidia/nemotron-3-super-120b-a12b:free",
        "description": "Nemotron 3 Super 120B — complex analysis and reasoning",
        "cost_per_1m_input_tokens": 0.0,
        "cost_per_1m_output_tokens": 0.0,
    },
    "embedding": {
        "provider": "openrouter",
        "model_name": "nvidia/nemotron-3-super-120b-a12b:free",
        "description": "ChromaDB uses FastEmbed locally; fallback for LLM-based tasks",
        "cost_per_1m_input_tokens": 0.0,
        "cost_per_1m_output_tokens": 0.0,
    },
}

# Available models per provider
AVAILABLE_MODELS: dict[str, list[str]] = {
    "openai": [
        # 2026 generation (verified live 2026-10-20). 5.6-luna is the
        # cheapest 1M-ctx tier; 6-luna / 6-sol are the current GA flagship
        # line (dateless IDs from 4.6+ gen in the ecosystem). o3 / o4-mini
        # are the current o-series default.
        "gpt-6-luna",
        "gpt-6-sol",
        "gpt-5.6-luna",
        "o3",
        "o4-mini",
        # Pre-existing 2025-era entries (kept to preserve per-task
        # preferences). Note: gpt-3.5-turbo, gpt-4, gpt-4-turbo, o1, o3-mini
        # were DEPRECATED on OpenAI's deprecations page (shut down 2026-10-23,
        # 3 days before the catalog refresh). They remain selectable so
        # saved user preferences don't break; new picks should use 5.6/6 + o3/o4 above.
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-4-turbo",
        "gpt-3.5-turbo",
        "o1",
        "o3-mini",
        "o1-mini",
        "gpt-4",
        # Embeddings (unchanged — text-embedding-3 still current).
        "text-embedding-3-small",
        "text-embedding-3-large",
    ],
    "anthropic": [
        # 2026 generation (verified live 2026-10-20). Dateless IDs from
        # the 4.6 generation on. Opus 5.5 INTENTIONALLY OMITTED: Anthropic's
        # deprecations page says 4.7+ rejects any non-default `temperature`
        # (only the default `1.0` accepted), and our `create_model` always
        # sends `temperature=0.0`. Lifting that is a create_model call-site
        # decision tracked as Phase D.2 follow-up.
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
        # Pre-existing 4.5 / 3.5 / 3 Opus (kept to preserve saved user
        # preferences). All three are DEPRECATED per Anthropic's page:
        # sonnet-4-5 retires 2026-11-30, 3.5-sonnet retired 2025-10-28,
        # 3-opus retired 2026-01-05. New picks should use the 5.5 line above.
        "claude-sonnet-4-5-20250929",
        "claude-haiku-4-5-20251001",
        "claude-3-5-sonnet-20241022",
        "claude-3-opus-20240229",
    ],
    "google": [
        # 2026 generation (verified live 2026-10-20). 4-argon is the new
        # top flagship. 3.6/3.8-flash are the Flash-tier default for new
        # project onboarding.
        "gemini-4-argon",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        # Pre-existing 2025-era entries (kept). gemini-1.5-pro/flash and
        # 1.0-pro are off Google's deprecations window. gemini-2.0-flash-exp
        # shut down 2026-06-01. New picks should use 4-argon / 3.8-flash above.
        "gemini-1.5-pro",
        "gemini-1.5-flash",
        "gemini-1.0-pro",
        "gemini-2.0-flash-exp",
    ],
    "openrouter": [
        "nvidia/nemotron-3-super-120b-a12b:free",
        "meta-llama/llama-3.3-70b-instruct:free",
        "openai/gpt-oss-120b:free",
        "google/gemma-4-31b-it:free",
        "deepseek/deepseek-chat",
        "openai/gpt-4o-mini",
    ],
    "ollama": [
        "llama3.2:3b",
        "llama3.1:8b",
        "mistral:7b",
    ],
    # The local runtime has no curated list on purpose: it serves whatever
    # the machine holds, and a list written here would be a claim that goes
    # stale the moment the runtime changes. Its catalogue is the runtime's
    # own answer, read live (GET /api/v1/settings/models/live).
    "local": [],
    "together": [
        "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        "Qwen/Qwen2.5-72B-Instruct-Turbo",
        "deepseek-ai/DeepSeek-R1",
        "mistralai/Mistral-Small-24B-Instruct-2501",
        "meta-llama/Llama-3.2-11B-Vision-Instruct-Turbo",
        "meta-llama/Llama-3.1-8B-Instruct-Turbo",
    ],
    "fireworks": [
        "accounts/fireworks/models/llama-v3p3-70b-instruct",
        "accounts/fireworks/models/deepseek-r1",
        "accounts/fireworks/models/qwen2p5-72b-instruct",
        "accounts/fireworks/models/llama-v3p3-8b-instruct",
        "accounts/fireworks/models/llama-v3p2-3b-instruct",
    ],
    "huggingface": [
        "meta-llama/Llama-3.3-70B-Instruct",
        "Qwen/Qwen2.5-72B-Instruct",
        "deepseek-ai/DeepSeek-V3",
        "meta-llama/Llama-3.1-8B-Instruct",
        "mistralai/Mistral-7B-Instruct-v0.3",
    ],
    "grok": [
        "grok-2-1212",
        "grok-2-vision-1212",
        "grok-beta",
    ],
    "deepseek": [
        # 2026 V4 line (verified live 2026-10-20). V4.1-flash is the
        # first Flash-tier model with native visual understanding.
        "deepseek-flash",
        "deepseek-v4-pro",
        # Pre-existing 2025-era entries (kept; all deprecated 2026-07-24
        # per DeepSeek changelog). New picks should use the V4 line above.
        "deepseek-reasoner",
        "deepseek-chat",
        "deepseek-coder",
    ],
    "zai": [
        "glm-4.7-flash",
        "glm-4.7",
        "glm-4.6v",
    ],
    "moonshot": [
        "moonshot-v1-8k",
        "moonshot-v1-32k",
        "moonshot-v1-128k",
    ],
    "opencode": [
        "glm-5.1",
        "kimi-k2.6",
        "deepseek-v4-pro",
    ],
    "groq": [
        # Groq retired the Llama models this list used to name, so every one
        # of them answered a 404. These are the models the API serves today
        # (measured 2026-12-02).
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "qwen/qwen3.6-27b",
        "qwen/qwen3.8-27b",
    ],
    "mistral": [
        "mistral-small-latest",
        "mistral-medium-latest",
        "mistral-large-latest",
    ],
    "qwen": [
        "qwen-plus-latest",
        "qwen-turbo-latest",
        "qwen-max-latest",
    ],
    "nvidia": [
        # The models NVIDIA NIM serves today (measured 2026-12-11 on
        # build.nvidia.com). The catalogue turns over weekly, so
        # NVIDIA_MODELS adds to this list without a code change.
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "nvidia/nemotron-3.5-bolt-e4b",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "nvidia/nemotron-3-ultra-550b-a55b",
        "z-ai/glm-5.3-flash",
        "minimaxai/minimax-m3.1-flash",
    ],
    "minimax": [
        # The demo's own primary provider (measured 2026-12-13 against the
        # provider catalogue). MINIMAX_MODELS adds to this list without a
        # code change, the same way it does for the provider.
        "MiniMax-M3.1-Flash",
        "MiniMax-M2.7",
    ],
}


@dataclass
class ModelPreferenceData:
    """Dataclass for model preference data."""

    id: str
    user_id: str
    task_type: str
    provider: str
    model_name: str
    fallback_chain: Optional[list[dict[str, str]]] = None
    is_active: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class CostEstimate:
    """Cost estimate for model usage."""

    provider: str
    model_name: str
    input_cost_per_1m: Optional[float] = None
    output_cost_per_1m: Optional[float] = None
    estimated_tokens_per_request: int = 1000
    estimated_cost_per_request: Optional[float] = None


class ModelPreferenceService:
    """Service for managing per-task model preferences."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the service.

        Args:
            session: Database session
        """
        self.session = session

    async def get_user_preferences(self, user_id: str) -> list[TaskModelPreference]:
        """Get all model preferences for a user.

        Args:
            user_id: User ID

        Returns:
            List of TaskModelPreference objects
        """
        query = (
            select(TaskModelPreference)
            .where(TaskModelPreference.user_id == user_id)
            .order_by(TaskModelPreference.task_type)
        )

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_preference_by_task(
        self, user_id: str, task_type: str
    ) -> Optional[TaskModelPreference]:
        """Get model preference for a specific task type.

        Args:
            user_id: User ID
            task_type: Task type (chat, search, tools, analysis, embedding)

        Returns:
            TaskModelPreference if found, None otherwise
        """
        if task_type not in TASK_TYPES:
            raise ValueError(f"Invalid task_type: {task_type}. Must be one of {TASK_TYPES}")

        query = select(TaskModelPreference).where(
            and_(
                TaskModelPreference.user_id == user_id,
                TaskModelPreference.task_type == task_type,
            )
        )

        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def create_preference(
        self,
        user_id: str,
        task_type: str,
        provider: str,
        model_name: str,
        fallback_chain: Optional[list[dict[str, str]]] = None,
        is_active: bool = True,
    ) -> TaskModelPreference:
        """Create a new model preference.

        Args:
            user_id: User ID
            task_type: Task type
            provider: Provider name
            model_name: Model identifier
            fallback_chain: Ordered list of fallback models
            is_active: Whether the preference is active

        Returns:
            Created TaskModelPreference

        Raises:
            ValueError: If validation fails
        """
        # Validate task type
        if task_type not in TASK_TYPES:
            raise ValueError(f"Invalid task_type: {task_type}. Must be one of {TASK_TYPES}")

        # Validate provider and model
        self._validate_provider_model(provider, model_name)

        # Validate fallback chain
        if fallback_chain:
            self._validate_fallback_chain(fallback_chain, provider, model_name)

        # Check if preference already exists
        existing = await self.get_preference_by_task(user_id, task_type)
        if existing:
            raise ValueError(
                f"Preference already exists for task_type '{task_type}'. Use update instead."
            )

        preference = TaskModelPreference(
            id=str(uuid4()),
            user_id=user_id,
            task_type=task_type,
            provider=provider,
            model_name=model_name,
            fallback_chain=fallback_chain,
            is_active=is_active,
        )

        self.session.add(preference)
        await self.session.flush()
        await self.session.refresh(preference)

        logger.info(
            "Created model preference for user %s: %s/%s for task %s",
            sanitize_for_log(user_id[:8]),
            sanitize_for_log(provider),
            sanitize_for_log(model_name),
            sanitize_for_log(task_type),
        )

        return preference

    async def update_preference(
        self,
        user_id: str,
        preference_id: str,
        provider: Optional[str] = None,
        model_name: Optional[str] = None,
        fallback_chain: Optional[list[dict[str, str]]] = None,
        is_active: Optional[bool] = None,
    ) -> Optional[TaskModelPreference]:
        """Update an existing model preference.

        Args:
            user_id: User ID
            preference_id: Preference ID
            provider: New provider name
            model_name: New model identifier
            fallback_chain: New fallback chain
            is_active: New active status

        Returns:
            Updated TaskModelPreference if found, None otherwise
        """
        query = select(TaskModelPreference).where(
            and_(
                TaskModelPreference.id == preference_id,
                TaskModelPreference.user_id == user_id,
            )
        )

        result = await self.session.execute(query)
        preference = result.scalar_one_or_none()

        if not preference:
            return None

        # Update fields
        if provider is not None:
            preference.provider = provider

        if model_name is not None:
            preference.model_name = model_name

        if provider is not None or model_name is not None:
            self._validate_provider_model(preference.provider, preference.model_name)

        if fallback_chain is not None:
            self._validate_fallback_chain(
                fallback_chain, preference.provider, preference.model_name
            )
            preference.fallback_chain = fallback_chain

        if is_active is not None:
            preference.is_active = is_active

        preference.updated_at = datetime.now(UTC)

        await self.session.flush()
        await self.session.refresh(preference)

        logger.info(
            "Updated model preference %s for user %s",
            sanitize_for_log(preference_id[:8]),
            sanitize_for_log(user_id[:8]),
        )

        return preference

    async def delete_preference(self, user_id: str, preference_id: str) -> bool:
        """Delete a model preference.

        Args:
            user_id: User ID
            preference_id: Preference ID

        Returns:
            True if deleted, False if not found
        """
        query = delete(TaskModelPreference).where(
            and_(
                TaskModelPreference.id == preference_id,
                TaskModelPreference.user_id == user_id,
            )
        )

        result = await self.session.execute(query)

        if result.rowcount > 0:  # type: ignore[attr-defined]
            logger.info(
                "Deleted model preference %s for user %s",
                sanitize_for_log(preference_id[:8]),
                sanitize_for_log(user_id[:8]),
            )
            return True

        return False

    async def get_or_create_preference(self, user_id: str, task_type: str) -> TaskModelPreference:
        """Get existing preference or create with system default.

        Args:
            user_id: User ID
            task_type: Task type

        Returns:
            TaskModelPreference (existing or new with defaults)
        """
        existing = await self.get_preference_by_task(user_id, task_type)
        if existing:
            return existing

        # Create with system default
        default = SYSTEM_DEFAULTS.get(task_type, SYSTEM_DEFAULTS["chat"])
        return await self.create_preference(
            user_id=user_id,
            task_type=task_type,
            provider=default["provider"],
            model_name=default["model_name"],
        )

    def get_system_defaults(self) -> list[dict[str, Any]]:
        """Get system default model preferences.

        Returns:
            List of default configurations per task type
        """
        defaults = []
        for task_type, config in SYSTEM_DEFAULTS.items():
            defaults.append(
                {
                    "task_type": task_type,
                    "provider": config["provider"],
                    "model_name": config["model_name"],
                    "description": config.get("description"),
                    "cost_per_1m_input_tokens": config.get("cost_per_1m_input_tokens"),
                    "cost_per_1m_output_tokens": config.get("cost_per_1m_output_tokens"),
                }
            )
        return defaults

    def get_available_providers(self) -> list[str]:
        """Get list of available providers.

        Returns:
            List of provider names
        """
        return list(AVAILABLE_MODELS.keys())

    def get_available_models(self) -> dict[str, list[str]]:
        """Get available models per provider.

        Returns:
            Dictionary mapping provider names to model lists
        """
        return AVAILABLE_MODELS.copy()

    def get_cost_estimate(
        self,
        provider: str,
        model_name: str,
        estimated_tokens: int = 1000,
    ) -> CostEstimate:
        """Get cost estimate for using a model.

        Args:
            provider: Provider name
            model_name: Model identifier
            estimated_tokens: Estimated tokens per request

        Returns:
            CostEstimate with pricing information
        """
        # Try to find pricing in system defaults
        input_cost = None
        output_cost = None

        for config in SYSTEM_DEFAULTS.values():
            if config["provider"] == provider and config["model_name"] == model_name:
                input_cost = config.get("cost_per_1m_input_tokens")
                output_cost = config.get("cost_per_1m_output_tokens")
                break

        # Calculate estimated cost per request
        estimated_cost = None
        if input_cost is not None:
            # Assume 80% input, 20% output tokens
            input_tokens = int(estimated_tokens * 0.8)
            output_tokens = int(estimated_tokens * 0.2)

            input_cost_req = (input_cost / 1_000_000) * input_tokens
            output_cost_req = (output_cost or 0) / 1_000_000 * output_tokens
            estimated_cost = input_cost_req + output_cost_req

        return CostEstimate(
            provider=provider,
            model_name=model_name,
            input_cost_per_1m=input_cost,
            output_cost_per_1m=output_cost,
            estimated_tokens_per_request=estimated_tokens,
            estimated_cost_per_request=estimated_cost,
        )

    def _validate_provider_model(self, provider: str, model_name: str) -> None:
        """Validate provider and model combination.

        Args:
            provider: Provider name
            model_name: Model identifier

        Raises:
            ValueError: If provider or model is invalid
        """
        if provider not in AVAILABLE_MODELS:
            raise ValueError(
                f"Invalid provider: {provider}. "
                f"Available providers: {list(AVAILABLE_MODELS.keys())}"
            )

        if model_name not in AVAILABLE_MODELS[provider]:
            logger.warning(
                "Model '%s' not in known list for provider '%s'. Allowing for flexibility.",
                sanitize_for_log(model_name),
                sanitize_for_log(provider),
            )

    def _validate_fallback_chain(
        self,
        fallback_chain: list[dict[str, str]],
        primary_provider: str,
        primary_model: str,
    ) -> None:
        """Validate fallback chain configuration.

        Args:
            fallback_chain: List of fallback configurations
            primary_provider: Primary provider name
            primary_model: Primary model name

        Raises:
            ValueError: If fallback chain is invalid
        """
        if len(fallback_chain) > 5:
            raise ValueError("Fallback chain cannot exceed 5 models")

        # Check for duplicates including primary
        seen = {(primary_provider, primary_model)}
        for item in fallback_chain:
            if "provider" not in item or "model_name" not in item:
                raise ValueError("Each fallback must have 'provider' and 'model_name' fields")

            key = (item["provider"], item["model_name"])
            if key in seen:
                raise ValueError(f"Duplicate model in fallback chain: {key}")
            seen.add(key)

            # Validate provider/model exists
            self._validate_provider_model(item["provider"], item["model_name"])
