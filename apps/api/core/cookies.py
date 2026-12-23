"""Whether a cookie of this deployment may travel over HTTPS only."""

from typing import Any


def https_only(settings: Any) -> bool:
    """The address of the site decides, not the name of the environment.

    A deployment that calls itself "staging" and is served over HTTPS sent its
    session cookies without `Secure` - and a single plain-HTTP request to the
    host would have carried them in the open.
    """
    return str(settings.environment).lower() == "production" or str(
        getattr(settings, "frontend_url", "")
    ).lower().startswith("https://")
