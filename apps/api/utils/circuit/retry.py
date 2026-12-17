"""
Retry logic for LLM provider calls.

Separates the transient-error taxonomy and the retry decorator from the
circuit breaker itself, so the breaker modules can depend on the error
classes without pulling the whole resilience stack in.
"""

import asyncio
import logging
from typing import Any, Callable, Optional, TypeVar

# The log records keep the name the module had before the split, so an
# operator's filter on "utils.circuit" still catches them.
logger = logging.getLogger("utils.circuit")

# TypeVar for generic return types
T = TypeVar("T")


class TransientAPIError(Exception):
    """Base class for transient API errors that should be retried."""

    pass


class RateLimitError(TransientAPIError):
    """Raised when API rate limit is exceeded (HTTP 429)."""

    pass


class ServerError(TransientAPIError):
    """Raised when server returns a 5xx error."""

    pass


class AuthenticationError(Exception):
    """Raised when API key is invalid (HTTP 401). Should NOT retry."""

    pass


def is_retryable_error(exception: Exception) -> bool:
    """
    Determine if an exception should trigger a retry.

    Args:
        exception: The exception to evaluate

    Returns:
        True if retryable, False otherwise
    """
    # Check for HTTP status codes in exception messages
    exception_str = str(exception).lower()

    # Rate limit (429) - always retry
    if "429" in exception_str or "rate limit" in exception_str:
        return True

    # Server errors (500, 502, 503, 504) - retry
    if any(code in exception_str for code in ["500", "502", "503", "504"]):
        return True

    # Connection errors - retry
    if any(
        keyword in exception_str
        for keyword in [
            "connection",
            "timeout",
            "network",
            "dns",
            "temporary",
            "unavailable",
        ]
    ):
        return True

    # Authentication errors (401, 403) - do NOT retry
    if any(code in exception_str for code in ["401", "403", "unauthorized", "forbidden"]):
        return False

    # Default: don't retry unknown errors
    return False


def with_llm_retry(func: Callable[..., T], max_attempts: int = 3) -> Callable[..., T]:
    """
    Wrap a function with tenacity retry logic for LLM API calls.

    Retries on:
    - Rate limit errors (429)
    - Server errors (5xx)
    - Connection/timeout errors

    Does NOT retry:
    - Authentication errors (401, 403)
    - Invalid request errors (400)

    Args:
        func: Function to wrap
        max_attempts: Maximum number of retry attempts (default: 3)

    Returns:
        Wrapped function with retry logic

    Example:
        @with_llm_retry
        async def call_llm_api():
            return await provider.invoke(messages)
    """

    async def wrapper(*args: Any, **kwargs: Any) -> T:
        last_exception: Optional[Exception] = None
        last_error_type: Optional[type] = None

        for attempt in range(max_attempts):
            try:
                return await func(*args, **kwargs)  # type: ignore[misc,return-value,no-any-return]
            except Exception as e:
                last_exception = e
                exception_str = str(e).lower()

                # Check for authentication errors first - do NOT retry
                if any(
                    code in exception_str for code in ["401", "403", "unauthorized", "forbidden"]
                ):
                    # Raise immediately without retrying
                    raise AuthenticationError(str(e)) from e

                # Check if this is a retryable error
                if is_retryable_error(e):
                    # Store the error type for raising at the end
                    if "429" in exception_str or "rate limit" in exception_str:
                        last_error_type = RateLimitError
                    elif any(code in exception_str for code in ["500", "502", "503", "504"]):
                        last_error_type = ServerError
                    else:
                        last_error_type = TransientAPIError

                    # Wait with exponential backoff before retrying
                    if attempt < max_attempts - 1:
                        wait_time = min(2**attempt, 10)
                        await asyncio.sleep(wait_time)
                    continue

                # Unknown error - re-raise immediately
                raise

        # If we exhaust all retries, raise the appropriate error
        if last_exception:
            if last_error_type:
                raise last_error_type(str(last_exception)) from last_exception
            raise RuntimeError(f"Failed after {max_attempts} attempts") from last_exception

        # Should not reach here
        raise RuntimeError("Unexpected flow in retry logic")

    return wrapper  # type: ignore[return-value]
