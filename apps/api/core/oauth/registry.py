"""
The OAuth providers this deployment can sign in with.

One place answers two questions for every provider: is it configured, and
how is it built. The start route, the callback and the capabilities endpoint
all ask here, so a button the interface shows is always one the endpoints
accept - and the callback builds the provider the flow was started with,
instead of assuming Google.

Apple is not listed: its web flow answers with a form POST and needs a paid
developer account, and it stays behind its own route until both exist.
"""

from typing import Any, Callable, Optional

from core.oauth.base import OAuthProvider

SUPPORTED_PROVIDERS = ("google", "github", "microsoft", "linkedin")


def _text(value: Any) -> Optional[str]:
    """A configured string, or None (a mock, an empty value, a None)."""
    return value if isinstance(value, str) and value.strip() else None


def redirect_uri(settings: Any, provider: str) -> Optional[str]:
    """The callback the provider returns to.

    Google keeps its own setting first, because the deployments configured
    before the other providers carry only ``GOOGLE_REDIRECT_URI``. Every other
    provider uses the shared ``OAUTH_REDIRECT_URI`` and falls back to Google's,
    which is the same route.
    """
    shared = _text(getattr(settings, "oauth_redirect_uri", None))
    google = _text(getattr(settings, "google_redirect_uri", None))
    if provider == "google":
        return google or shared
    return shared or google


def _credentials(settings: Any, provider: str) -> tuple[Optional[str], Optional[str]]:
    return (
        _text(getattr(settings, f"{provider}_client_id", None)),
        _text(getattr(settings, f"{provider}_client_secret", None)),
    )


def is_enabled(settings: Any, provider: str) -> bool:
    """The operator switched the provider on."""
    if provider not in SUPPORTED_PROVIDERS:
        return False
    return getattr(settings, f"auth_oauth_{provider}_enabled", False) is True


def is_configured(settings: Any, provider: str) -> bool:
    """Switched on, with its credentials and a callback URI."""
    client_id, client_secret = _credentials(settings, provider)
    return bool(
        is_enabled(settings, provider)
        and client_id
        and client_secret
        and redirect_uri(settings, provider)
    )


def build(settings: Any, provider: str) -> OAuthProvider:
    """The provider, built from the settings. Call ``is_configured`` first."""
    client_id, client_secret = _credentials(settings, provider)
    uri = redirect_uri(settings, provider)
    if not (client_id and client_secret and uri):
        raise ValueError(f"{provider} OAuth is not configured")

    factories: dict[str, Callable[[], OAuthProvider]] = {
        "google": lambda: _google(client_id, client_secret, uri),
        "github": lambda: _github(client_id, client_secret, uri),
        "microsoft": lambda: _microsoft(
            client_id, client_secret, uri, _text(getattr(settings, "microsoft_tenant", None))
        ),
        "linkedin": lambda: _linkedin(client_id, client_secret, uri),
    }
    if provider not in factories:
        raise ValueError(f"Unsupported OAuth provider: {provider}")
    return factories[provider]()


# The classes are imported at call time, through the package, so a test that
# patches ``core.oauth.GoogleOAuthProvider`` reaches the provider built here.
def _google(client_id: str, client_secret: str, uri: str) -> OAuthProvider:
    from core import oauth

    return oauth.GoogleOAuthProvider(client_id, client_secret, uri)


def _github(client_id: str, client_secret: str, uri: str) -> OAuthProvider:
    from core import oauth

    return oauth.GitHubOAuthProvider(client_id, client_secret, uri)


def _microsoft(
    client_id: str, client_secret: str, uri: str, tenant: Optional[str]
) -> OAuthProvider:
    from core import oauth

    return oauth.MicrosoftOAuthProvider(client_id, client_secret, uri, tenant=tenant or "common")


def _linkedin(client_id: str, client_secret: str, uri: str) -> OAuthProvider:
    from core import oauth

    return oauth.LinkedInOAuthProvider(client_id, client_secret, uri)
