"""
Multi-provider and multi-API key circuit breaker.

The provider breaker tracks failures at two levels: per API key and for the
provider as a whole. The manager chains providers together and falls back
down the chain when a key or a provider is exhausted.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Callable, Optional, TypeVar

from .breaker import CircuitState
from .retry import AuthenticationError

# The log records keep the name the module had before the split, so an
# operator's filter on "utils.circuit" still catches them.
logger = logging.getLogger("utils.circuit")

# TypeVar for generic return types
T = TypeVar("T")


@dataclass
class KeyCircuitBreakerStats:
    """Statistics for circuit breaker at API key level."""

    key_index: int  # Index in the provider's key list
    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    current_state: CircuitState = CircuitState.CLOSED

    def failure_rate(self) -> float:
        """Calculate current failure rate for this key."""
        total = self.successful_calls + self.failed_calls
        if total == 0:
            return 0.0
        return self.failed_calls / total


@dataclass
class ProviderCircuitBreakerStats:
    """Statistics for circuit breaker at provider level (aggregates all keys)."""

    provider: str
    total_keys: int  # Total number of keys configured for this provider
    active_key_index: int  # Currently selected key index
    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    rejected_calls: int = 0
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    current_state: CircuitState = CircuitState.CLOSED
    key_stats: list[KeyCircuitBreakerStats] = field(default_factory=list)

    def failure_rate(self) -> float:
        """Calculate current failure rate across all keys."""
        total = self.successful_calls + self.failed_calls
        if total == 0:
            return 0.0
        return self.failed_calls / total

    def get_failed_keys_count(self) -> int:
        """Get number of keys that are currently OPEN."""
        return sum(1 for ks in self.key_stats if ks.current_state == CircuitState.OPEN)


class ProviderCircuitBreaker:
    """
    Circuit breaker that tracks failures at both provider and API key levels.

    Hierarchy:
    Provider Circuit Breaker (this class)
    ├── Key 0 Circuit Breaker
    ├── Key 1 Circuit Breaker
    └── Key N Circuit Breaker

    State transitions:
    1. Key failures → Key OPEN → try next key
    2. All keys OPEN → Provider OPEN → try next provider
    3. Key success → Key HALF_OPEN → Key CLOSED
    4. Provider success → Provider HALF_OPEN → Provider CLOSED

    Usage:
        breaker = ProviderCircuitBreaker(
            provider="openai",
            total_keys=3,
            key_failure_threshold=5,
        )

        try:
            result = await breaker.call(func, key_index=0)
        except ProviderCircuitBreakerOpenError:
            # All keys failed, use next provider
            result = await fallback_provider_call()
    """

    def __init__(
        self,
        provider: str,
        total_keys: int,
        key_failure_threshold: int = 5,
        provider_failure_threshold: int = 15,
        timeout_seconds: float = 60.0,
    ):
        """
        Initialize provider circuit breaker with key-level tracking.

        Args:
            provider: Provider name
            total_keys: Number of API keys configured for this provider
            key_failure_threshold: Failures before marking a key as OPEN
            provider_failure_threshold: Failures before marking provider as OPEN
            timeout_seconds: Cooldown before attempting recovery
        """
        self.provider = provider
        self.total_keys = total_keys
        self.key_failure_threshold = key_failure_threshold
        self.provider_failure_threshold = provider_failure_threshold
        self.timeout_seconds = timeout_seconds
        self._lock = asyncio.Lock()

        # Initialize stats for provider and each key
        self.stats = ProviderCircuitBreakerStats(
            provider=provider,
            total_keys=total_keys,
            active_key_index=0,
            key_stats=[KeyCircuitBreakerStats(key_index=i) for i in range(total_keys)],
        )

    async def call(self, func: Callable[..., T], key_index: int, *args: Any, **kwargs: Any) -> T:
        """
        Execute function through circuit breaker with specific key.

        Wraps the function with tenacity retry logic for transient errors.

        Args:
            func: Function to call
            key_index: Which API key to use
            *args: Positional args for function
            **kwargs: Keyword args for function

        Returns:
            Function result

        Raises:
            ProviderCircuitBreakerOpenError: If all keys are OPEN (provider is OPEN)
            AuthenticationError: If API key is invalid (401/403)
            Exception: If function call raises an exception after retries
        """
        async with self._lock:
            self.stats.total_calls += 1
            key_stats = self.stats.key_stats[key_index]

            # Check if this specific key is OPEN
            if key_stats.current_state == CircuitState.OPEN:
                # Check if we should try this key again
                if key_stats.last_failure_time is not None:
                    elapsed = (datetime.now(tz=UTC) - key_stats.last_failure_time).total_seconds()
                    if elapsed >= self.timeout_seconds:
                        # Transition to half-open for this key
                        logger.info(
                            "Key %d for provider '%s': OPEN -> HALF_OPEN (after cooldown)",
                            key_index,
                            self.provider,
                        )
                        key_stats.current_state = CircuitState.HALF_OPEN
                        self.stats.active_key_index = key_index
                    else:
                        # Key is still OPEN, try next key
                        next_key = self._get_next_available_key(key_index)
                        if next_key is not None:
                            logger.info(
                                "Key %d for provider '%s' is OPEN, switching to key %d",
                                key_index,
                                self.provider,
                                next_key,
                            )
                            self.stats.active_key_index = next_key
                            raise KeySwitchError(self.provider, key_index, next_key)
                        else:
                            # All keys are OPEN, provider is OPEN
                            if self.stats.current_state != CircuitState.OPEN:
                                logger.warning(
                                    "All keys for provider '%s' are OPEN, marking provider as OPEN",
                                    self.provider,
                                )
                                self.stats.current_state = CircuitState.OPEN
                            self.stats.rejected_calls += 1
                            raise ProviderCircuitBreakerOpenError(self.provider)

            # Check if provider is OPEN
            if self.stats.current_state == CircuitState.OPEN:
                if self.stats.last_failure_time is not None:
                    elapsed = (datetime.now(tz=UTC) - self.stats.last_failure_time).total_seconds()
                    if elapsed >= self.timeout_seconds:
                        # Transition to half-open for provider
                        logger.info(
                            "Provider '%s': OPEN -> HALF_OPEN (after cooldown)",
                            self.provider,
                        )
                        self.stats.current_state = CircuitState.HALF_OPEN
                        # Reset first key to half-open
                        self.stats.key_stats[0].current_state = CircuitState.HALF_OPEN
                        self.stats.active_key_index = 0
                    else:
                        self.stats.rejected_calls += 1
                        raise ProviderCircuitBreakerOpenError(self.provider)

        # Execute the function call with retry logic
        start = time.perf_counter()
        try:
            result: T = await func(*args, **kwargs)  # type: ignore[misc]
            elapsed = (time.perf_counter() - start) * 1000

            async with self._lock:
                self._on_success(key_index, elapsed)

            return result

        except AuthenticationError:
            # Authentication errors should NOT be retried
            # Mark this key as permanently failed
            elapsed = (time.perf_counter() - start) * 1000
            async with self._lock:
                self._on_failure(key_index, elapsed)
                # Immediately mark key as OPEN to prevent further attempts
                key_stats.current_state = CircuitState.OPEN
                logger.error(
                    "Key %d for provider '%s' is invalid (401), marking as OPEN",
                    key_index,
                    self.provider,
                )
            raise

        except Exception:
            # Unexpected error or transient error after retries
            elapsed = (time.perf_counter() - start) * 1000
            async with self._lock:
                self._on_failure(key_index, elapsed)
            raise

    def _on_success(self, key_index: int, elapsed_ms: float) -> None:
        """Handle successful call."""
        self.stats.successful_calls += 1
        self.stats.last_success_time = datetime.now(tz=UTC)
        key_stats = self.stats.key_stats[key_index]
        key_stats.successful_calls += 1
        key_stats.last_failure_time = None

        # Close the key circuit if it was half-open
        if key_stats.current_state == CircuitState.HALF_OPEN:
            logger.info(
                "Key %d for provider '%s': HALF_OPEN -> CLOSED (recovered)",
                key_index,
                self.provider,
            )
            key_stats.current_state = CircuitState.CLOSED

        # Check if we should close provider circuit
        if self.stats.current_state == CircuitState.HALF_OPEN:
            # Close provider if we have successful calls
            logger.info(
                "Provider '%s': HALF_OPEN -> CLOSED (recovered)",
                self.provider,
            )
            self.stats.current_state = CircuitState.CLOSED

    def _on_failure(self, key_index: int, elapsed_ms: float) -> None:
        """Handle failed call."""
        self.stats.failed_calls += 1
        self.stats.last_failure_time = datetime.now(tz=UTC)
        key_stats = self.stats.key_stats[key_index]
        key_stats.failed_calls += 1
        key_stats.last_failure_time = datetime.now(tz=UTC)

        # Check if we should open this key's circuit
        if key_stats.failed_calls >= self.key_failure_threshold:
            if key_stats.current_state != CircuitState.OPEN:
                logger.warning(
                    "Key %d for provider '%s': CLOSED -> OPEN (threshold exceeded)",
                    key_index,
                    self.provider,
                )
                key_stats.current_state = CircuitState.OPEN

                # Check if all keys are now OPEN
                failed_keys = self.stats.get_failed_keys_count()
                if failed_keys >= self.total_keys:
                    logger.error(
                        "All %d keys for provider '%s' are OPEN",
                        self.total_keys,
                        self.provider,
                    )
                    self.stats.current_state = CircuitState.OPEN

    def _get_next_available_key(self, current_key_index: int) -> Optional[int]:
        """
        Get next available key that is not OPEN.

        Args:
            current_key_index: Current key index

        Returns:
            Next available key index or None if all keys are OPEN
        """
        # Try keys in order starting from current + 1
        for i in range(self.total_keys):
            next_idx = (current_key_index + 1 + i) % self.total_keys
            if self.stats.key_stats[next_idx].current_state != CircuitState.OPEN:
                return next_idx
        return None

    def get_stats(self) -> dict[str, Any]:
        """
        Get circuit breaker statistics.

        Returns:
            Dict with current stats
        """
        return {
            "provider": self.stats.provider,
            "state": self.stats.current_state.value,
            "active_key_index": self.stats.active_key_index,
            "total_keys": self.stats.total_keys,
            "failed_keys": self.stats.get_failed_keys_count(),
            "total_calls": self.stats.total_calls,
            "successful_calls": self.stats.successful_calls,
            "failed_calls": self.stats.failed_calls,
            "rejected_calls": self.stats.rejected_calls,
            "failure_rate": self.stats.failure_rate(),
            "last_failure_time": self.stats.last_failure_time.isoformat()
            if self.stats.last_failure_time
            else None,
            "last_success_time": self.stats.last_success_time.isoformat()
            if self.stats.last_success_time
            else None,
            "key_stats": [
                {
                    "key_index": ks.key_index,
                    "state": ks.current_state.value,
                    "total_calls": ks.total_calls,
                    "successful_calls": ks.successful_calls,
                    "failed_calls": ks.failed_calls,
                    "failure_rate": ks.failure_rate(),
                }
                for ks in self.stats.key_stats
            ],
        }

    def reset(self) -> None:
        """Reset circuit breaker to closed state for all keys."""
        logger.info("Provider circuit breaker for '%s': reset to CLOSED", self.provider)
        self.stats = ProviderCircuitBreakerStats(
            provider=self.provider,
            total_keys=self.total_keys,
            active_key_index=0,
            key_stats=[KeyCircuitBreakerStats(key_index=i) for i in range(self.total_keys)],
        )


class KeySwitchError(Exception):
    """Raised when a key fails and we need to switch to the next key."""

    def __init__(self, provider: str, failed_key_index: int, next_key_index: int):
        self.provider = provider
        self.failed_key_index = failed_key_index
        self.next_key_index = next_key_index
        super().__init__(
            f"Key {failed_key_index} for provider '{provider}' failed, "
            f"switching to key {next_key_index}"
        )


class ProviderCircuitBreakerOpenError(Exception):
    """Raised when all keys for a provider are OPEN and requests should fail fast."""

    def __init__(self, provider: str):
        self.provider = provider
        super().__init__(f"All keys for provider '{provider}' have failed. Circuit is open.")


class CircuitBreakerManager:
    """
    Manager for provider circuit breakers with multi-key support.

    Provides fallback chain: Provider1(Key1→Key2) → Provider2(Key1→Key2) → Ollama

    Usage:
        manager = CircuitBreakerManager()
        result = await manager.call_with_fallback(
            providers=["openai", "anthropic"],
            func=make_llm_call,
            provider_keys={
                "openai": ["key1", "key2"],
                "anthropic": ["key1"],
            },
        )
    """

    def __init__(self) -> None:
        """Initialize the circuit breaker manager."""
        self._provider_breakers: dict[str, ProviderCircuitBreaker] = {}
        self._lock = asyncio.Lock()

    async def get_provider_breaker(
        self,
        provider: str,
        total_keys: int,
        key_failure_threshold: int = 5,
    ) -> ProviderCircuitBreaker:
        """
        Get or create provider circuit breaker.

        Args:
            provider: Provider name
            total_keys: Number of API keys for this provider
            key_failure_threshold: Failures before switching keys

        Returns:
            ProviderCircuitBreaker instance
        """
        async with self._lock:
            if provider not in self._provider_breakers:
                self._provider_breakers[provider] = ProviderCircuitBreaker(
                    provider=provider,
                    total_keys=total_keys,
                    key_failure_threshold=key_failure_threshold,
                )
            return self._provider_breakers[provider]

    async def call_with_fallback(
        self,
        providers: list[str],
        provider_keys: dict[str, list[str]],
        func: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """
        Execute function with automatic fallback across providers and keys.

        Fallback chain:
        Provider1[Key0 → Key1 → ...] → Provider2[Key0 → Key1 → ...] → ... → Ollama

        Args:
            providers: Ordered list of providers to try
            provider_keys: Dict mapping provider name to list of API keys
            func: Function to call (receives provider and key_index as kwargs)
            *args: Positional args for function
            **kwargs: Additional keyword args for function

        Returns:
            Function result

        Raises:
            RuntimeError: If all providers and keys fail
        """
        last_exception: Optional[Exception] = None

        for provider in providers:
            keys = provider_keys.get(provider, [])
            if not keys:
                logger.warning("No keys configured for provider '%s'", provider)
                continue

            # Get or create breaker for this provider
            breaker = await self.get_provider_breaker(
                provider=provider,
                total_keys=len(keys),
            )

            # Try each key for this provider
            for key_index in range(len(keys)):
                try:
                    # Inject provider and key_index into function kwargs
                    # Capture loop variables with default arguments to avoid late binding
                    result = await breaker.call(
                        lambda p=provider, ki=key_index, ak=keys[key_index]: func(
                            provider=p,
                            key_index=ki,
                            api_key=ak,
                        ),
                        key_index=key_index,
                    )
                    return result

                except KeySwitchError as e:
                    # Circuit breaker is switching to next key automatically
                    # Continue to next iteration to use the new key
                    logger.info("Key switch: %s", e)
                    continue

                except ProviderCircuitBreakerOpenError as e:
                    # All keys for this provider are OPEN, try next provider
                    logger.warning("Provider %s circuit is open: %s", provider, e)
                    last_exception = e
                    break  # Break key loop, try next provider

                except Exception as e:
                    # Unexpected error, try next key
                    logger.error(
                        "Unexpected error with provider '%s', key %d: %s",
                        provider,
                        key_index,
                        e,
                    )
                    last_exception = e
                    continue

        # If we get here, all providers and keys failed
        raise RuntimeError(
            f"All providers and keys failed. Last error: {last_exception}"
        ) from last_exception

    def get_all_stats(self) -> dict[str, dict[str, Any]]:
        """
        Get stats for all provider circuit breakers.

        Returns:
            Dict mapping provider name to stats
        """
        return {
            provider: breaker.get_stats() for provider, breaker in self._provider_breakers.items()
        }

    async def reset_all(self) -> None:
        """Reset all provider circuit breakers."""
        async with self._lock:
            for breaker in self._provider_breakers.values():
                breaker.reset()


# Global circuit breaker manager instance
_manager = CircuitBreakerManager()


def get_circuit_breaker_manager() -> CircuitBreakerManager:
    """
    Get the global circuit breaker manager.

    Returns:
        CircuitBreakerManager instance
    """
    return _manager
