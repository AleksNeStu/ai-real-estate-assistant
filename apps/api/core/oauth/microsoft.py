"""Microsoft Entra ID provider (work, school and personal accounts).

The identity comes from the ID token the token endpoint returns. That token
arrives over TLS directly from Microsoft, so - as OpenID Connect Core
§3.1.3.7 allows - the issuer is validated by the TLS connection rather than by
the token signature; the audience, the issuer's shape and the expiry are still
checked here.

THE E-MAIL IS NOT TRUSTED BY DEFAULT

In a multi-tenant app the ``email`` claim is whatever the tenant's admin typed
into the directory, and Microsoft does not verify it. The address counts as
verified only when the token carries ``xms_edov`` (the e-mail domain is a
verified domain of the tenant) - an optional claim the app registration has
to request. Without it the account signs in by its object id and never links
to an existing account by e-mail.
"""

import time
from typing import Optional
from urllib.parse import urlencode

import jwt

from core.oauth.base import OAuthError, OAuthProvider, OAuthUserInfo, http_client

LOGIN_HOST = "https://login.microsoftonline.com"
DEFAULT_SCOPES = ["openid", "email", "profile"]


class MicrosoftOAuthProvider(OAuthProvider):
    """Microsoft identity platform v2.0, authorization code flow with PKCE."""

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        tenant: str = "common",
    ):
        super().__init__(client_id, client_secret, redirect_uri)
        self.tenant = tenant or "common"

    @property
    def name(self) -> str:
        return "microsoft"

    @property
    def _base(self) -> str:
        return f"{LOGIN_HOST}/{self.tenant}/oauth2/v2.0"

    def get_authorization_url(
        self,
        state: str,
        code_challenge: Optional[str] = None,
        scope: Optional[list[str]] = None,
    ) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "response_mode": "query",
            "scope": " ".join(scope or DEFAULT_SCOPES),
            "state": state,
            "prompt": "select_account",
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        return f"{self._base}/authorize?{urlencode(params)}"

    async def exchange_code(self, code: str, code_verifier: Optional[str] = None) -> dict:
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code",
            "scope": " ".join(DEFAULT_SCOPES),
        }
        if code_verifier:
            data["code_verifier"] = code_verifier
        async with http_client() as client:
            response = await client.post(f"{self._base}/token", data=data)
        body = response.json() if response.content else {}
        if response.status_code != 200:
            message = body.get("error_description") or body.get("error") or response.text
            raise OAuthError(f"Token exchange failed: {message}", self.name)
        return body  # type: ignore[no-any-return]

    async def get_user_info(self, access_token: str) -> OAuthUserInfo:
        # The identity is in the ID token; see verify_and_get_user.
        raise OAuthError("Microsoft sign-in reads the ID token", self.name)

    async def verify_and_get_user(
        self, code: str, code_verifier: Optional[str] = None
    ) -> OAuthUserInfo:
        tokens = await self.exchange_code(code, code_verifier)
        id_token = tokens.get("id_token")
        if not id_token:
            raise OAuthError("No ID token in the response", self.name)
        return self.user_from_id_token(id_token)

    def user_from_id_token(self, id_token: str) -> OAuthUserInfo:
        try:
            claims = jwt.decode(id_token, options={"verify_signature": False})
        except jwt.PyJWTError as exc:
            raise OAuthError(f"Unreadable ID token: {type(exc).__name__}", self.name) from None

        if claims.get("aud") != self.client_id:
            raise OAuthError("ID token audience mismatch", self.name)
        issuer = str(claims.get("iss", ""))
        if not (issuer.startswith(f"{LOGIN_HOST}/") and issuer.endswith("/v2.0")):
            raise OAuthError("ID token issuer is not Microsoft", self.name)
        exp = claims.get("exp")
        if not isinstance(exp, (int, float)) or exp < time.time() - 60:
            raise OAuthError("ID token expired", self.name)

        oid = claims.get("oid") or claims.get("sub")
        if not oid:
            raise OAuthError("ID token has no subject", self.name)

        email = claims.get("email") or claims.get("preferred_username")
        if isinstance(email, str) and "@" not in email:
            email = None
        verified = claims.get("xms_edov") in (True, "true", "1", 1)

        return OAuthUserInfo(
            provider=self.name,
            provider_user_id=str(oid),
            email=email if isinstance(email, str) else None,
            email_verified=bool(email) and verified,
            name=claims.get("name"),
            given_name=claims.get("given_name"),
            family_name=claims.get("family_name"),
        )
