"""
The model a tool speaks with.

A tool that builds its own model bypasses the spending limits and the per-user
preference cascade: it builds a model the application never chose.

The order here is the one the application uses everywhere else:

1. the model the caller resolved and injected - that is the model the
   user chose, and it is the first choice;
2. ``NO_MODEL`` says the application decided against one - no key, or the
   limit is reached - and the tool does without;
3. only a standalone tool, told nothing, falls back to the configured
   provider, and it says so when it cannot.
"""

import logging
from typing import Any, Optional

from langchain_core.language_models import BaseChatModel

from config.settings import get_settings

logger = logging.getLogger(__name__)


class _NoModel:
    """The type of NO_MODEL."""

    def __repr__(self) -> str:
        return "NO_MODEL"


# Pass it as `llm` when the request must not reach a model. None is not enough:
# a tool that gets None builds one on the deployment's account.
NO_MODEL: Any = _NoModel()


def resolve_tool_llm(
    injected: Optional[BaseChatModel] = None,
    *,
    task_type: str = "tools",
    model_id: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> Optional[BaseChatModel]:
    """The model this tool should speak with.

    Args:
        injected: The model the caller resolved. Used as is.
        task_type: The name of the feature, for the log line.
        model_id: The model to ask for in the fallback case.
        temperature: The temperature for the fallback case.
        max_tokens: The token budget for the fallback case.
    """
    if injected is NO_MODEL:
        return None
    if injected is not None:
        return injected

    settings = get_settings()

    if settings.llm_test_double:
        from core.test_double import get_test_double

        return get_test_double()

    try:
        from models.provider_factory import ModelProviderFactory

        kwargs: dict[str, Any] = {
            "model_id": model_id or settings.default_model or "gpt-4o-mini",
            "provider_name": settings.default_provider,
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        return ModelProviderFactory.create_model(**kwargs)
    except Exception as exc:
        logger.warning("No LLM available for %s: %s", task_type, exc)
        return None
