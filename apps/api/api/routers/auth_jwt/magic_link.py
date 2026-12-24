"""The passwordless e-mail link: availability, sending and its constants."""

import logging

from fastapi import (
    Request,
)

from .oauth import (
    _frontend_url,
)

logger = logging.getLogger("api.routers.auth_jwt")


MAGIC_LINK_TTL_SECONDS = 900


MAGIC_LINK_TTL_SECONDS = 900
MAGIC_LINK_PER_ADDRESS = 3


MAGIC_LINK_PER_ADDRESS = 3
MAGIC_LINK_WINDOW_SECONDS = 900


MAGIC_LINK_WINDOW_SECONDS = 900
_MAGIC_LINK_SENT = "If the address can sign in, a link is on its way."


def _magic_link_available(request: Request) -> bool:
    from . import get_settings

    settings = get_settings()
    return bool(
        getattr(settings, "auth_magic_link_enabled", False) is True
        and getattr(request.app.state, "email_enabled", False)
        and _frontend_url()
    )


async def _send_magic_link(email: str, link: str, language: str = "en") -> None:
    from . import get_email_service

    try:
        await get_email_service().send_magic_link_email(
            to=email, link=link, minutes=MAGIC_LINK_TTL_SECONDS // 60, language=language
        )
    except Exception as exc:  # noqa: BLE001 - a failed send must not surface
        logger.warning("Magic link e-mail failed: %s", type(exc).__name__)
