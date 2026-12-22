#!/usr/bin/env python3
"""Tell the IndexNow engines which pages of the deployed site changed.

Runs after a successful roll. It reads the LIVE sitemap, keeps the entries
whose ``lastmod`` is recent, proves that the site serves the key file of this
repository, and submits those URLs in one request. The protocol is for changed
pages: sending the whole site on every deploy is what it asks sites not to do.

Input: ``SITE_URL`` (the public address). Nothing secret is read or printed -
the key is a public file by design. Exit codes: 0 submitted or nothing to
submit, 1 the submission failed, 2 the site is not configured for it.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

ENDPOINT = "https://api.indexnow.org/indexnow"
PUBLIC_DIR = Path(__file__).resolve().parents[2] / "apps" / "web" / "public"
FRESH_DAYS = 14
MAX_URLS = 10_000
TIMEOUT = 20
NAMESPACE = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def find_key(public_dir: Path = PUBLIC_DIR) -> str | None:
    """The IndexNow key: a file named after its own content."""
    for path in sorted(public_dir.glob("*.txt")):
        if (
            re.fullmatch(r"[0-9a-f]{32}", path.stem)
            and path.read_text().strip() == path.stem
        ):
            return path.stem
    return None


def fresh_urls(
    sitemap: str, host: str, now: datetime, days: int = FRESH_DAYS
) -> list[str]:
    """The URLs of this host whose ``lastmod`` is within ``days``."""
    # The sitemap is our own deployment's, fetched over HTTPS from SITE_URL.
    root = ET.fromstring(sitemap)  # noqa: S314  # nosec B314
    since = now - timedelta(days=days)
    urls: list[str] = []
    for entry in root.findall("s:url", NAMESPACE):
        loc = (entry.findtext("s:loc", "", NAMESPACE) or "").strip()
        raw = (entry.findtext("s:lastmod", "", NAMESPACE) or "").strip()
        if urlsplit(loc).netloc != host or not raw:
            continue
        try:
            changed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            continue
        if changed.tzinfo is None:
            changed = changed.replace(tzinfo=timezone.utc)
        if changed >= since:
            urls.append(loc)
    return urls[:MAX_URLS]


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "indexnow-submit/1.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310  # nosec B310
        return response.read().decode("utf-8")


def submit(host: str, key: str, urls: list[str]) -> int:
    body = json.dumps(
        {
            "host": host,
            "key": key,
            "keyLocation": f"https://{host}/{key}.txt",
            "urlList": urls,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "indexnow-submit/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310  # nosec B310
        return response.status


def main() -> int:
    site = os.environ.get("SITE_URL", "").strip().rstrip("/")
    parts = urlsplit(site)
    key = find_key()
    if parts.scheme != "https" or not parts.netloc or key is None:
        print("IndexNow is not configured: it needs an https SITE_URL and a key file")
        return 2
    try:
        if fetch(f"{site}/{key}.txt").strip() != key:
            print(
                "the site does not serve this repository's IndexNow key; nothing was sent"
            )
            return 2
        urls = fresh_urls(
            fetch(f"{site}/sitemap.xml"), parts.netloc, datetime.now(timezone.utc)
        )
        if not urls:
            print("no page changed recently; nothing to submit")
            return 0
        status = submit(parts.netloc, key, urls)
    except (urllib.error.URLError, TimeoutError, ET.ParseError) as error:
        print(f"IndexNow submission failed: {error}")
        return 1
    print(f"IndexNow accepted {len(urls)} URLs (HTTP {status})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
