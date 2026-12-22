"""The IndexNow submission: which pages it names, and when it stays silent."""

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "ops" / "indexnow_submit.py"
spec = importlib.util.spec_from_file_location("indexnow_submit", SCRIPT)
assert spec and spec.loader
indexnow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(indexnow)

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)
SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://demo.example.com/en</loc><lastmod>2026-12-20T00:00:00.000Z</lastmod></url>
<url><loc>https://demo.example.com/en/old</loc><lastmod>2026-11-01T00:00:00.000Z</lastmod></url>
<url><loc>https://demo.example.com/en/undated</loc></url>
<url><loc>https://other.example.com/en</loc><lastmod>2026-12-21</lastmod></url>
</urlset>"""


def test_only_recent_pages_of_this_host_are_submitted():
    assert indexnow.fresh_urls(SITEMAP, "demo.example.com", NOW) == ["https://demo.example.com/en"]


def test_the_repository_ships_a_valid_key_file():
    key = indexnow.find_key()
    assert key is not None
    assert (indexnow.PUBLIC_DIR / f"{key}.txt").read_text().strip() == key


def test_a_file_that_is_not_its_own_name_is_not_a_key(tmp_path):
    (tmp_path / ("a" * 32 + ".txt")).write_text("something else")
    (tmp_path / "robots.txt").write_text("robots")
    assert indexnow.find_key(tmp_path) is None


def test_a_deployment_without_an_address_sends_nothing(monkeypatch):
    monkeypatch.delenv("SITE_URL", raising=False)
    monkeypatch.setattr(
        indexnow, "submit", lambda *_: (_ for _ in ()).throw(AssertionError("sent"))
    )
    assert indexnow.main() == 2


def test_a_site_that_serves_another_key_gets_no_submission(monkeypatch):
    monkeypatch.setenv("SITE_URL", "https://demo.example.com")
    monkeypatch.setattr(indexnow, "fetch", lambda _url: "not the key")
    monkeypatch.setattr(
        indexnow, "submit", lambda *_: (_ for _ in ()).throw(AssertionError("sent"))
    )
    assert indexnow.main() == 2
