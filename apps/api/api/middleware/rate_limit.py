"""
IP-based sliding window rate limiting middleware.

Enforces configurable request-per-minute limits with stricter
bounds on authentication endpoints. Returns 429 with Retry-After
header when exceeded.
"""

import asyncio
import time
import uuid
from collections import defaultdict
from typing import Any

from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from config.settings import get_settings
from utils.free_tier import client_ip as request_client_ip

# Default RPM for general endpoints
DEFAULT_RPM = 600

# Stricter limits for auth endpoints (requests per minute)
AUTH_PATHS = {
    "/api/v1/auth/login": 20,
    "/api/v1/auth/register": 10,
    "/api/v1/auth/forgot-password": 5,
    "/api/v1/auth/reset-password": 5,
    "/api/v1/auth/verify-email": 10,
}

# Window size in seconds
WINDOW_SECONDS = 60


class SlidingWindowRateLimiter:
    """In-memory sliding window rate limiter keyed by client IP."""

    def __init__(self, default_rpm: int = DEFAULT_RPM) -> None:
        self.default_rpm = default_rpm
        # ip -> list of request timestamps
        self._requests: dict[str, list[float]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._last_sweep = time.monotonic()

    async def is_allowed(self, key: str, limit: int) -> tuple[bool, int]:
        """Check if request is allowed. Returns (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - WINDOW_SECONDS

        async with self._lock:
            # Every window, the addresses that went quiet are dropped: a
            # dict keyed by every address ever seen only grows.
            if now - self._last_sweep >= WINDOW_SECONDS:
                self._sweep(cutoff)
                self._last_sweep = now

            # Prune old entries
            self._requests[key] = [t for t in self._requests[key] if t > cutoff]

            if len(self._requests[key]) >= limit:
                # Calculate retry-after from oldest request in window
                oldest = self._requests[key][0]
                retry_after = int(oldest + WINDOW_SECONDS - now) + 1
                return False, max(retry_after, 1)

            self._requests[key].append(now)
            return True, 0

    def get_stats(self) -> dict[str, Any]:
        """Return current stats for metrics."""
        return {
            "enabled": True,
            "default_rpm": self.default_rpm,
            "tracked_ips": len(self._requests),
        }

    def _sweep(self, cutoff: float) -> None:
        expired_keys = [k for k, v in self._requests.items() if all(t <= cutoff for t in v)]
        for k in expired_keys:
            del self._requests[k]

    async def cleanup(self) -> None:
        """Remove expired entries (also run by is_allowed once per window)."""
        cutoff = time.monotonic() - WINDOW_SECONDS
        async with self._lock:
            self._sweep(cutoff)

    def reset(self) -> None:
        """Clear all tracked request timestamps."""
        self._requests.clear()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware that enforces rate limits per client IP."""

    def __init__(self, app: Any, limiter: SlidingWindowRateLimiter) -> None:
        super().__init__(app)
        self.limiter = limiter

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        settings = get_settings()
        if not settings.api_rate_limit_enabled:
            return await call_next(request)  # type: ignore[no-any-return]

        # Skip rate limiting for health and metrics endpoints
        path = request.url.path
        if path in ("/health", "/api/v1/health", "/metrics", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)  # type: ignore[no-any-return]

        # The sign-in routes have a limit of their own, and a count of their own:
        # one count for everything refused the sign-up of a visitor who had
        # looked at a few pages in the last minute.
        limit = self._get_limit_for_path(path)
        route = next((prefix for prefix in AUTH_PATHS if path.startswith(prefix)), "")

        # The caller's address as the edge knows it: cf-connecting-ip, else
        # the right-most X-Forwarded-For hop, else the socket. The left-most
        # hop is the browser's own claim and would let it pick its bucket.
        client_ip = request_client_ip(request)

        allowed, retry_after = await self.limiter.is_allowed(f"{client_ip}{route}", limit)

        if not allowed:
            headers = {
                "Retry-After": str(retry_after),
                "Content-Type": "application/json",
                "X-RateLimit-Limit": str(limit),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(retry_after),
            }
            request_id = (
                request.headers.get("X-Request-ID")
                or getattr(request.state, "request_id", None)
                or uuid.uuid4().hex
            )
            headers["X-Request-ID"] = request_id
            return Response(
                content=f'{{"detail":"Rate limit exceeded. Retry after {retry_after}s."}}',
                status_code=429,
                headers=headers,
            )

        response = await call_next(request)

        # Add rate limit headers to successful responses
        response.headers["X-RateLimit-Limit"] = str(limit)
        remaining = max(0, limit - 1)  # Approximate
        response.headers["X-RateLimit-Remaining"] = str(remaining)

        return response  # type: ignore[no-any-return]

    def _get_limit_for_path(self, path: str) -> int:
        """Return the rate limit for a given path."""
        for auth_path, limit in AUTH_PATHS.items():
            if path.startswith(auth_path):
                return limit
        return self.limiter.default_rpm


def add_rate_limit_middleware(app: FastAPI) -> None:
    """Add rate limiting middleware to the FastAPI application."""
    settings = get_settings()
    rpm = settings.api_rate_limit_rpm if settings.api_rate_limit_enabled else 999999
    limiter = SlidingWindowRateLimiter(default_rpm=rpm)
    app.state.rate_limiter = limiter
    app.add_middleware(RateLimitMiddleware, limiter=limiter)


# Per-route limits for the anonymous forms that write a row or send a message
# (agent contact, viewing request, visitor lead). The middleware's budget is
# per minute for everything; a form that writes to the database gets its own,
# much smaller one, counted per address.
_route_limiters: list[SlidingWindowRateLimiter] = []


def per_ip_route_limit(limit_per_minute: int, scope: str):
    """FastAPI dependency: at most `limit_per_minute` calls per address to one route."""
    from fastapi import HTTPException, status

    limiter = SlidingWindowRateLimiter(default_rpm=limit_per_minute)
    _route_limiters.append(limiter)

    async def _guard(request: Request) -> None:
        if not get_settings().api_rate_limit_enabled:
            return
        key = f"{scope}:{request_client_ip(request)}"
        allowed, retry_after = await limiter.is_allowed(key, limit_per_minute)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests from this address. Please wait a minute and try again.",
                headers={"Retry-After": str(retry_after)},
            )

    return _guard


def reset_route_limits() -> None:
    """Forget every per-route count (tests start from a clean slate)."""
    for limiter in _route_limiters:
        limiter.reset()
