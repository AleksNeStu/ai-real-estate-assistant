"""A site served over HTTPS marks its cookies, whatever it calls itself."""

from types import SimpleNamespace

import pytest
from fastapi import Response

from api.routers import auth_jwt
from core.cookies import https_only


@pytest.mark.parametrize(
    ("environment", "address", "expected"),
    [
        ("staging", "https://demo.example.com", True),
        ("production", "http://localhost:3000", True),
        ("development", "http://localhost:3000", False),
        ("staging", None, False),
    ],
)
def test_the_address_of_the_site_decides(environment, address, expected):
    settings = SimpleNamespace(environment=environment, frontend_url=address)
    assert https_only(settings) is expected


def test_the_session_cookies_follow_it(monkeypatch):
    """The public demo runs as "staging", and its session travelled unmarked."""
    monkeypatch.setattr(
        auth_jwt,
        "get_settings",
        lambda: SimpleNamespace(environment="staging", frontend_url="https://demo.example.com"),
    )
    response = Response()

    auth_jwt._set_auth_cookies(response, "access", "refresh")
    auth_jwt._oauth_cookie(response, "oauth_state", "state")

    set_now = [c for c in response.headers.getlist("set-cookie") if "Max-Age=0" not in c]
    assert len(set_now) == 4
    assert all("; Secure" in cookie for cookie in set_now)
