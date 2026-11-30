"""The GitHub, Microsoft and LinkedIn providers and the provider registry."""

import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest

from core.oauth import (
    GitHubOAuthProvider,
    LinkedInOAuthProvider,
    MicrosoftOAuthProvider,
    OAuthError,
    registry,
)
from core.oauth import base as oauth_base
from core.oauth.github import pick_verified_email

CB = "https://realty.example.test/api/v1/auth/oauth/callback"


def _id_token(**claims) -> str:
    payload = {
        "aud": "ms-client",
        "iss": "https://login.microsoftonline.com/tenant-1/v2.0",
        "exp": int(time.time()) + 600,
        "oid": "object-1",
        "tid": "tenant-1",
        "name": "Ada Agent",
        "email": "ada@agency.example",
    }
    payload.update(claims)
    return jwt.encode(payload, "unused-signing-key-for-tests-only", algorithm="HS256")


class TestGitHubEmail:
    def test_primary_verified_wins(self):
        assert pick_verified_email(
            [
                {"email": "a@x.test", "primary": False, "verified": True},
                {"email": "b@x.test", "primary": True, "verified": True},
            ]
        ) == ("b@x.test", True)

    def test_any_verified_when_the_primary_is_not(self):
        assert pick_verified_email(
            [
                {"email": "p@x.test", "primary": True, "verified": False},
                {"email": "v@x.test", "primary": False, "verified": True},
            ]
        ) == ("v@x.test", True)

    def test_unverified_primary_is_returned_untrusted(self):
        assert pick_verified_email([{"email": "p@x.test", "primary": True}]) == (
            "p@x.test",
            False,
        )

    @pytest.mark.parametrize("entries", [None, {}, [], [{"no": "email"}]])
    def test_nothing_usable(self, entries):
        assert pick_verified_email(entries) == (None, False)

    @pytest.mark.asyncio
    async def test_a_bad_code_is_an_oauth_error(self, monkeypatch):
        monkeypatch.setattr(
            oauth_base,
            "HTTP_TRANSPORT",
            httpx.MockTransport(
                lambda r: httpx.Response(200, json={"error": "bad_verification_code"})
            ),
        )
        provider = GitHubOAuthProvider("gh", "secret", CB)
        with pytest.raises(OAuthError, match="bad_verification_code"):
            await provider.exchange_code("nope")


class TestMicrosoft:
    def provider(self, tenant="common"):
        return MicrosoftOAuthProvider("ms-client", "secret", CB, tenant=tenant)

    def test_authorization_url_uses_the_tenant_and_pkce(self):
        url = urlparse(self.provider("organizations").get_authorization_url("st", "chal"))
        assert url.path == "/organizations/oauth2/v2.0/authorize"
        query = parse_qs(url.query)
        assert query["code_challenge"] == ["chal"]
        assert query["redirect_uri"] == [CB]
        assert "openid" in query["scope"][0]

    def test_the_object_id_is_the_identity_and_the_email_is_untrusted_by_default(self):
        info = self.provider().user_from_id_token(_id_token())
        assert info.provider_user_id == "object-1"
        assert info.email == "ada@agency.example"
        assert info.email_verified is False

    def test_xms_edov_makes_the_email_trusted(self):
        info = self.provider().user_from_id_token(_id_token(xms_edov=True))
        assert info.email_verified is True

    @pytest.mark.parametrize(
        "claims, message",
        [
            ({"aud": "someone-else"}, "audience"),
            ({"iss": "https://evil.example/v2.0"}, "issuer"),
            ({"exp": int(time.time()) - 3600}, "expired"),
            ({"oid": None, "sub": None}, "subject"),
        ],
    )
    def test_a_token_that_is_not_ours_is_refused(self, claims, message):
        with pytest.raises(OAuthError, match=message):
            self.provider().user_from_id_token(_id_token(**claims))

    def test_a_username_that_is_not_an_address_is_no_email(self):
        info = self.provider().user_from_id_token(
            _id_token(email=None, preferred_username="ada-agent")
        )
        assert info.email is None

    @pytest.mark.asyncio
    async def test_the_flow_reads_the_id_token_of_the_token_response(self, monkeypatch):
        token = _id_token(xms_edov=True)

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.path == "/common/oauth2/v2.0/token"
            assert "code_verifier=v" in request.content.decode()
            return httpx.Response(200, json={"access_token": "a", "id_token": token})

        monkeypatch.setattr(oauth_base, "HTTP_TRANSPORT", httpx.MockTransport(handler))
        info = await self.provider().verify_and_get_user("code", "v")
        assert info.provider == "microsoft"
        assert info.email_verified is True


class TestLinkedIn:
    def test_no_pkce_in_the_url(self):
        provider = LinkedInOAuthProvider("li", "secret", CB)
        assert provider.supports_pkce is False
        query = parse_qs(urlparse(provider.get_authorization_url("st", "chal")).query)
        assert "code_challenge" not in query
        assert query["scope"] == ["openid profile email"]

    @pytest.mark.asyncio
    async def test_userinfo_maps_the_oidc_claims(self, monkeypatch):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/oauth/v2/accessToken":
                return httpx.Response(200, json={"access_token": "li-token"})
            return httpx.Response(
                200,
                json={
                    "sub": "li-1",
                    "email": "broker@example.test",
                    "email_verified": True,
                    "name": "Bo Broker",
                    "locale": {"language": "pl", "country": "PL"},
                },
            )

        monkeypatch.setattr(oauth_base, "HTTP_TRANSPORT", httpx.MockTransport(handler))
        info = await LinkedInOAuthProvider("li", "s", CB).verify_and_get_user("code")
        assert (info.provider_user_id, info.email, info.email_verified, info.locale) == (
            "li-1",
            "broker@example.test",
            True,
            "pl",
        )


class TestRegistry:
    def settings(self, **overrides):
        base = {
            "auth_oauth_github_enabled": True,
            "github_client_id": "gh",
            "github_client_secret": "s",
            "oauth_redirect_uri": None,
            "google_redirect_uri": CB,
        }
        base.update(overrides)
        return SimpleNamespace(**base)

    def test_the_shared_uri_falls_back_to_googles(self):
        assert registry.redirect_uri(self.settings(), "github") == CB
        assert registry.is_configured(self.settings(), "github") is True

    def test_off_without_the_flag_or_the_secret(self):
        assert (
            registry.is_configured(self.settings(auth_oauth_github_enabled=False), "github")
            is False
        )
        assert registry.is_configured(self.settings(github_client_secret=""), "github") is False

    def test_an_unknown_provider_is_never_enabled(self):
        assert registry.is_enabled(self.settings(), "myspace") is False

    def test_build_returns_the_named_provider(self):
        provider = registry.build(self.settings(), "github")
        assert provider.name == "github"
        assert provider.redirect_uri == CB
