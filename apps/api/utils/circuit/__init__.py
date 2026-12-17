"""
Circuit breaker pattern implementation for LLM provider calls.

Prevents cascading failures by:
1. Tracking failure rates per provider
2. Opening circuit after threshold exceeded
3. Allowing recovery after cooldown period
4. Providing fallback to alternative providers

State transitions:
CLOSED -> OPEN (failure threshold exceeded)
OPEN -> HALF_OPEN (cooldown period elapsed)
HALF_OPEN -> CLOSED (successful probe)
HALF_OPEN -> OPEN (failed probe)

The package is split along the seams of the concern:
- `retry`: the transient-error taxonomy and the retry decorator
- `breaker`: the single-provider breaker, its registry and the legacy wrapper
- `provider`: the multi-key / multi-provider breaker and the fallback manager
"""

import asyncio
import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from time import time
from typing import Any, Callable, Optional, TypeVar, cast

from .breaker import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerOpenError,
    CircuitBreakerRegistry,
    CircuitBreakerStats,
    CircuitState,
    execute_with_circuit_breaker,
    get_circuit_breaker_registry,
)
from .provider import (
    CircuitBreakerManager,
    KeyCircuitBreakerStats,
    KeySwitchError,
    ProviderCircuitBreaker,
    ProviderCircuitBreakerOpenError,
    ProviderCircuitBreakerStats,
    get_circuit_breaker_manager,
)
from .retry import (
    AuthenticationError,
    RateLimitError,
    ServerError,
    TransientAPIError,
    is_retryable_error,
    with_llm_retry,
)

# TypeVar for generic return types
T = TypeVar("T")

# The log records keep the name the module had before the split, so an
# operator's filter on "utils.circuit" still catches them.
logger = logging.getLogger("utils.circuit")

__all__ = [
    "Any",
    "AuthenticationError",
    "Callable",
    "CircuitBreaker",
    "CircuitBreakerConfig",
    "CircuitBreakerManager",
    "CircuitBreakerOpenError",
    "CircuitBreakerRegistry",
    "CircuitBreakerStats",
    "CircuitState",
    "Enum",
    "KeyCircuitBreakerStats",
    "KeySwitchError",
    "Optional",
    "ProviderCircuitBreaker",
    "ProviderCircuitBreakerOpenError",
    "ProviderCircuitBreakerStats",
    "RateLimitError",
    "ServerError",
    "T",
    "TransientAPIError",
    "UTC",
    "asyncio",
    "cast",
    "dataclass",
    "datetime",
    "deque",
    "execute_with_circuit_breaker",
    "field",
    "get_circuit_breaker_manager",
    "get_circuit_breaker_registry",
    "is_retryable_error",
    "logger",
    "time",
    "with_llm_retry",
]
