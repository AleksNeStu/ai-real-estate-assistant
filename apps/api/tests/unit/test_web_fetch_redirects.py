"""A redirect is checked again before it is followed."""

from unittest.mock import MagicMock, patch

from utils import web_fetch


def _resp(status, location=None, body=b""):
    r = MagicMock()
    r.status_code = status
    r.headers = {"location": location} if location else {"content-type": "text/plain"}
    r.__enter__ = lambda self: self
    r.__exit__ = lambda self, *a: False
    r.iter_content = lambda chunk_size=None: iter([body])
    r.encoding = "utf-8"
    return r


def test_a_redirect_to_an_unsafe_target_is_not_followed():
    calls = [_resp(302, "http://169.254.169.254/latest")]
    with (
        patch.object(web_fetch.requests, "get", side_effect=calls) as get,
        patch.object(web_fetch, "_url_is_safe", side_effect=lambda u, a: "169.254" not in u),
    ):
        out = web_fetch.fetch_url_text(
            "https://example.com", timeout_seconds=1, max_bytes=100, allowlist_domains=[]
        )
    assert out is None
    assert get.call_count == 1
    assert get.call_args.kwargs["allow_redirects"] is False


def test_more_than_three_redirects_give_up():
    calls = [_resp(302, f"https://example.com/{i}") for i in range(4)]
    with (
        patch.object(web_fetch.requests, "get", side_effect=calls),
        patch.object(web_fetch, "_url_is_safe", return_value=True),
    ):
        assert (
            web_fetch.fetch_url_text(
                "https://example.com", timeout_seconds=1, max_bytes=100, allowlist_domains=[]
            )
            is None
        )
