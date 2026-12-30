"""The optional challenge on the routes that mail an address a stranger typed.

A limit per address slows a script down; it does not stop one that changes its
own address. With both keys set (`TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY`)
these routes ask for a solved challenge before anything is written or sent.
"""

import logging

import httpx
from fastapi import Depends, HTTPException, Request, status

from .security import _get_client_ip

logger = logging.getLogger("api.routers.auth_jwt")

HEADER = "cf-turnstile-response"
_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
_TIMEOUT_SECONDS = 5.0


def challenge_site_key(settings: object) -> str | None:
    """The key the page shows the challenge with. None: this deployment asks for none."""
    site = getattr(settings, "turnstile_site_key", "")
    secret = getattr(settings, "turnstile_secret_key", "")
    if not (isinstance(site, str) and isinstance(secret, str)):
        return None
    return site if site and secret else None


async def _solved(secret: str, token: str, address: str) -> bool:
    """Ask the provider. An outage of it lets people in; only its own "no" keeps them out."""
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
            answer = await client.post(
                _VERIFY_URL, data={"secret": secret, "response": token, "remoteip": address}
            )
        answer.raise_for_status()
        return answer.json().get("success") is True
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("The challenge could not be checked: %s", type(exc).__name__)
        return True


def ask_challenge():
    """A dependency: the request carries a solved challenge, where one is asked for."""

    async def _check(request: Request) -> None:
        from . import get_settings

        settings = get_settings()
        if not challenge_site_key(settings):
            return
        token = request.headers.get(HEADER, "").strip()
        if token and await _solved(settings.turnstile_secret_key, token, _get_client_ip(request)):
            return
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please complete the security check and try again.",
        )

    return Depends(_check)
