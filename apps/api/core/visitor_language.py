"""The language a visitor reads the site in."""

from typing import Optional

from starlette.requests import Request

# What the site puts into a cookie when somebody chooses a language.
CHOSEN = "NEXT_LOCALE"

# The languages of the interface, `apps/web/src/i18n/config.ts`.
LANGUAGES = frozenset({"pl", "en", "ru", "de", "fr", "es", "it", "pt", "tr", "uk"})


def _known(tag: Optional[str]) -> Optional[str]:
    code = (tag or "").split(";")[0].strip().lower()[:2]
    return code if code in LANGUAGES else None


def language_of(request: Request) -> str:
    """The language that was chosen on the site, or the first the browser asks for."""
    wanted = [
        request.cookies.get(CHOSEN),
        *(request.headers.get("accept-language") or "").split(","),
    ]
    return next(filter(None, map(_known, wanted)), "en")
