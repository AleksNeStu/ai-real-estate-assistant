"""LinkedIn provider ("Sign In with LinkedIn using OpenID Connect").

The userinfo endpoint answers the standard OIDC claims, ``email_verified``
included. LinkedIn's web flow does not take the PKCE parameters, so the
start route does not send them; the state cookie still guards the callback.
"""

from typing import Optional
from urllib.parse import urlencode

from core.oauth.base import OAuthError, OAuthProvider, OAuthUserInfo, http_client

LINKEDIN_AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
LINKEDIN_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
LINKEDIN_USERINFO_URL = "https://api.linkedin.com/v2/userinfo"

DEFAULT_SCOPES = ["openid", "profile", "email"]


class LinkedInOAuthProvider(OAuthProvider):
    """LinkedIn OpenID Connect."""

    supports_pkce = False

    @property
    def name(self) -> str:
        return "linkedin"

    def get_authorization_url(
        self,
        state: str,
        code_challenge: Optional[str] = None,
        scope: Optional[list[str]] = None,
    ) -> str:
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(scope or DEFAULT_SCOPES),
            "state": state,
        }
        return f"{LINKEDIN_AUTH_URL}?{urlencode(params)}"

    async def exchange_code(self, code: str, code_verifier: Optional[str] = None) -> dict:
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": self.redirect_uri,
        }
        async with http_client() as client:
            response = await client.post(LINKEDIN_TOKEN_URL, data=data)
        body = response.json() if response.content else {}
        if response.status_code != 200:
            message = body.get("error_description") or body.get("error") or response.text
            raise OAuthError(f"Token exchange failed: {message}", self.name)
        return body  # type: ignore[no-any-return]

    async def get_user_info(self, access_token: str) -> OAuthUserInfo:
        async with http_client() as client:
            response = await client.get(
                LINKEDIN_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}
            )
        if response.status_code != 200:
            raise OAuthError("Failed to get the LinkedIn profile", self.name)
        data = response.json()
        return OAuthUserInfo(
            provider=self.name,
            provider_user_id=str(data.get("sub", "")),
            email=data.get("email"),
            email_verified=data.get("email_verified") is True,
            name=data.get("name"),
            given_name=data.get("given_name"),
            family_name=data.get("family_name"),
            picture=data.get("picture"),
            locale=(data.get("locale") or {}).get("language")
            if isinstance(data.get("locale"), dict)
            else data.get("locale"),
        )
