"""OAuth integration module."""

from core.oauth.base import OAuthError, OAuthProvider, OAuthUserInfo
from core.oauth.github import GitHubOAuthProvider
from core.oauth.google import GoogleOAuthProvider
from core.oauth.linkedin import LinkedInOAuthProvider
from core.oauth.microsoft import MicrosoftOAuthProvider

# Apple OAuth is optional - requires ES256 private key
try:
    from core.oauth.apple import AppleOAuthProvider
except ImportError:
    AppleOAuthProvider = None  # type: ignore[misc,assignment]

__all__ = [
    "OAuthError",
    "OAuthProvider",
    "OAuthUserInfo",
    "GitHubOAuthProvider",
    "GoogleOAuthProvider",
    "LinkedInOAuthProvider",
    "MicrosoftOAuthProvider",
    "AppleOAuthProvider",
]
