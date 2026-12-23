"""Rate limiting, client identity and session cookies for the auth router."""

import logging
import time
from typing import Optional

from fastapi import (
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)

from core.cookies import https_only
from core.jwt import generate_csrf_token

logger = logging.getLogger("api.routers.auth_jwt")


# Auth-specific rate limiting (in-memory, per-instance)
_auth_rate_limits: dict[str, list[float]] = {}


def _check_auth_rate_limit(
    key: str,
    max_requests: int,
    window_seconds: int = 60,
) -> tuple[bool, int]:
    """Check auth-specific rate limit."""
    now = time.time()
    window_start = now - window_seconds

    if key not in _auth_rate_limits:
        _auth_rate_limits[key] = []

    _auth_rate_limits[key] = [ts for ts in _auth_rate_limits[key] if ts > window_start]

    if len(_auth_rate_limits[key]) >= max_requests:
        oldest = min(_auth_rate_limits[key])
        retry_after = int(oldest + window_seconds - now) + 1
        return False, max(1, retry_after)

    _auth_rate_limits[key].append(now)
    return True, 0


def _get_client_ip(request: Request) -> str:
    """Get client IP from request - the same key every limiter uses
    (cf-connecting-ip, then the right-most external X-Forwarded-For hop,
    then the socket; a client-sent x-real-ip is never trusted)."""
    from utils.free_tier import client_ip

    return client_ip(request)


def auth_rate_limit(max_requests: int, window_seconds: int = 60):
    """Dependency-based rate limiter for auth endpoints.

    Returns a FastAPI dependency that checks rate limits before the
    endpoint runs. This preserves the original endpoint signature so
    that FastAPI's dependency injection continues to work correctly.
    """

    async def _check(request: Request) -> None:
        client_ip = _get_client_ip(request)
        key = f"auth:{request.url.path}:{client_ip}"
        allowed, retry_after = _check_auth_rate_limit(key, max_requests, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many requests. Try again in {retry_after}s.",
                headers={"Retry-After": str(retry_after)},
            )

    return Depends(_check)


# Signing out and the list of sessions need the cookie as well. With the narrow
# path the browser kept it to itself, and a sign-out left the session open.
_REFRESH_PATH = "/api/v1/auth"
_NARROW_REFRESH_PATH = "/api/v1/auth/refresh"


def _set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
    csrf_token: Optional[str] = None,
) -> None:
    """Set authentication cookies on response."""
    from . import (
        get_access_token_expire_minutes,
        get_refresh_token_expire_days,
        get_settings,
    )

    settings = get_settings()

    # Access token cookie (short-lived)
    access_max_age = get_access_token_expire_minutes() * 60
    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=access_max_age,
        path="/",
        httponly=True,
        secure=https_only(settings),
        samesite="strict",
    )

    # Refresh token cookie (long-lived, sent to the sign-in routes only)
    response.delete_cookie(key="refresh_token", path=_NARROW_REFRESH_PATH)
    refresh_max_age = get_refresh_token_expire_days() * 24 * 60 * 60
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        max_age=refresh_max_age,
        path=_REFRESH_PATH,
        httponly=True,
        secure=https_only(settings),
        samesite="strict",
    )

    # CSRF token cookie (for double-submit pattern).
    #
    # The cookie is ALWAYS set, and it is generated here when the caller has
    # none. It used to be set only when a caller passed a token - and no
    # caller did - so the cookie never existed, while the CSRF middleware
    # (which enforces only when ENVIRONMENT=production) rejected every
    # state-changing request with "CSRF token missing". A deployment that
    # set ENVIRONMENT=production was therefore a deployment whose login, its
    # search and its chat all answered 403. The token is readable by
    # JavaScript on purpose: the browser sends it back in the header.
    #
    # It is also how a page knows that there is a session to renew, so it lives
    # as long as the refresh token and not as the access token.
    response.set_cookie(
        key="csrf_token",
        value=csrf_token or generate_csrf_token(),
        max_age=refresh_max_age,
        path="/",
        httponly=False,  # Must be readable by JavaScript
        secure=https_only(settings),
        samesite="strict",
    )


def _clear_auth_cookies(response: Response) -> None:
    """Clear authentication cookies."""
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path=_REFRESH_PATH)
    response.delete_cookie(key="refresh_token", path=_NARROW_REFRESH_PATH)
    response.delete_cookie(key="csrf_token", path="/")


def _get_client_info(request: Request) -> tuple[Optional[str], Optional[str]]:
    """Extract client info from request."""
    user_agent = request.headers.get("user-agent")
    # Handle proxied requests
    forwarded = request.headers.get("x-forwarded-for")
    client_host = request.client.host if request.client else None
    ip_address = forwarded or client_host
    if ip_address and "," in ip_address:
        ip_address = ip_address.split(",")[0].strip()
    return user_agent, ip_address
