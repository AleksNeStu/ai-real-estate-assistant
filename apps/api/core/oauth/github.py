"""GitHub OAuth App provider.

GitHub's user object carries an e-mail only when the user made one public,
and it never says whether that address is verified. The verified address is
read from ``/user/emails`` instead: the primary one when it is verified,
otherwise any verified one. An account with no verified address signs in
with its numeric id as the stable identity and no trusted e-mail.
"""

from typing import Optional
from urllib.parse import urlencode

from core.oauth.base import OAuthError, OAuthProvider, OAuthUserInfo, http_client

GITHUB_AUTH_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"
GITHUB_EMAILS_URL = "https://api.github.com/user/emails"

DEFAULT_SCOPES = ["read:user", "user:email"]

_API_HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}


class GitHubOAuthProvider(OAuthProvider):
    """GitHub OAuth App (web application flow)."""

    @property
    def name(self) -> str:
        return "github"

    def get_authorization_url(
        self,
        state: str,
        code_challenge: Optional[str] = None,
        scope: Optional[list[str]] = None,
    ) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(scope or DEFAULT_SCOPES),
            "state": state,
            "allow_signup": "true",
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        return f"{GITHUB_AUTH_URL}?{urlencode(params)}"

    async def exchange_code(self, code: str, code_verifier: Optional[str] = None) -> dict:
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": self.redirect_uri,
        }
        if code_verifier:
            data["code_verifier"] = code_verifier
        async with http_client() as client:
            response = await client.post(
                GITHUB_TOKEN_URL, data=data, headers={"Accept": "application/json"}
            )
        body = response.json() if response.content else {}
        # GitHub answers 200 with an "error" field for a bad code.
        if response.status_code != 200 or "error" in body:
            message = body.get("error_description") or body.get("error") or response.text
            raise OAuthError(f"Token exchange failed: {message}", self.name)
        return body  # type: ignore[no-any-return]

    async def get_user_info(self, access_token: str) -> OAuthUserInfo:
        headers = {**_API_HEADERS, "Authorization": f"Bearer {access_token}"}
        async with http_client() as client:
            user_response = await client.get(GITHUB_USER_URL, headers=headers)
            if user_response.status_code != 200:
                raise OAuthError("Failed to get the GitHub user", self.name)
            emails_response = await client.get(GITHUB_EMAILS_URL, headers=headers)

        user = user_response.json()
        email, verified = None, False
        if emails_response.status_code == 200:
            email, verified = pick_verified_email(emails_response.json())
        if email is None and user.get("email"):
            # A public address GitHub did not list as verified is not trusted.
            email, verified = user["email"], False

        return OAuthUserInfo(
            provider=self.name,
            provider_user_id=str(user.get("id", "")),
            email=email,
            email_verified=verified,
            name=user.get("name") or user.get("login"),
            picture=user.get("avatar_url"),
        )


def pick_verified_email(entries: object) -> tuple[Optional[str], bool]:
    """The primary verified address, else any verified one, else none."""
    if not isinstance(entries, list):
        return None, False
    rows = [e for e in entries if isinstance(e, dict) and isinstance(e.get("email"), str)]
    for row in rows:
        if row.get("primary") and row.get("verified"):
            return row["email"], True
    for row in rows:
        if row.get("verified"):
            return row["email"], True
    for row in rows:
        if row.get("primary"):
            return row["email"], False
    return None, False
