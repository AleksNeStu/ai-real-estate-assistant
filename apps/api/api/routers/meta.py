"""
The repository behind this deployment.

The interface shows a star button with the live count, because the stars are
the metric the open-source edition is measured by. The count comes from the
public GitHub API; the browser never calls GitHub itself (the CSP and the rate
limit both argue against it), so the backend asks once an hour and serves the
cached answer to every visitor.

Nothing here can break a page: when GitHub does not answer, the endpoint still
answers 200 with ``stars: null``, and the button renders without a count.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Optional

import httpx
from fastapi import APIRouter

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Meta"])

DEFAULT_REPO = "AleksNeStu/ai-real-estate-assistant"
CACHE_SECONDS = 3600.0
# A failure is remembered for a shorter time, so a GitHub hiccup does not
# hide the count for an hour - and a rate-limited deployment does not ask
# again on every request.
FAILURE_CACHE_SECONDS = 300.0
TIMEOUT_SECONDS = 4.0

_cache: dict[str, Any] = {"at": 0.0, "ttl": 0.0, "value": None}


def repo_slug() -> str:
    """``owner/name`` of the repository: ``BUILD_REPO`` when the deploy sets it."""
    raw = (os.getenv("BUILD_REPO") or "").strip()
    if raw.startswith("https://github.com/"):
        raw = raw[len("https://github.com/") :]
    raw = raw.strip("/")
    if raw.count("/") == 1 and all(raw.split("/")):
        return raw
    return DEFAULT_REPO


def _reset_cache() -> None:
    """For tests."""
    _cache.update({"at": 0.0, "ttl": 0.0, "value": None})


async def _fetch(slug: str) -> tuple[Optional[int], Optional[int]]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "realty-demo"}
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        response = await client.get(f"https://api.github.com/repos/{slug}", headers=headers)
    response.raise_for_status()
    body = response.json()
    stars = body.get("stargazers_count")
    forks = body.get("forks_count")
    return (
        stars if isinstance(stars, int) else None,
        forks if isinstance(forks, int) else None,
    )


@router.get("/meta/repo")
async def get_repo_meta() -> dict[str, Any]:
    """The repository, its stars and its forks - cached, never failing."""
    now = time.monotonic()
    if _cache["value"] is not None and now - _cache["at"] < _cache["ttl"]:
        cached: dict[str, Any] = _cache["value"]
        return cached

    slug = repo_slug()
    stars: Optional[int] = None
    forks: Optional[int] = None
    ttl = CACHE_SECONDS
    try:
        stars, forks = await _fetch(slug)
    except Exception as exc:  # noqa: BLE001 - the page must render regardless
        logger.info("GitHub repository metadata unavailable: %s", type(exc).__name__)
        ttl = FAILURE_CACHE_SECONDS

    value = {
        "repo": slug,
        "repo_url": f"https://github.com/{slug}",
        "stars": stars,
        "forks": forks,
    }
    _cache.update({"at": now, "ttl": ttl, "value": value})
    return value
