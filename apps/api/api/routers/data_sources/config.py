"""The rules the config of a data source has to answer to."""

import logging
import math
from datetime import date
from typing import Any, Optional

from fastapi import HTTPException

from config.settings import settings
from data.places import find_place

logger = logging.getLogger("api.routers.data_sources")

# The most sales a register source reads in one sync. A busy city registers
# tens of thousands of sales a year, and every sale of them becomes a
# listing the deployment holds in memory while the sync runs - so the read
# is bounded, and a source that asks for more is told so when it is written.
_MAX_REGISTER_SALES = 10_000


def _refuse_unusable_config(source_type: str, config: dict[str, Any]) -> None:
    """Refuse a config the product cannot use, and say why.

    A config is written by an operator, so the answer belongs to them: the
    request is refused with 422 and the reason - the city the site does not
    know, the url that is not a url - instead of the 500 that said
    "Internal server error" and left the operator to guess.
    """
    try:
        _validate_config(source_type, config)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def _validate_config(source_type: str, config: dict[str, Any]) -> None:
    """The rules a config has to answer to."""
    if source_type == "url":
        if "url" not in config:
            raise ValueError("URL source requires 'url' in config")
        url = config["url"]
        if not url.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")

    elif source_type == "portal_api":
        if "portal" not in config:
            raise ValueError("Portal API source requires 'portal' in config")

    elif source_type == "json":
        if "data" not in config and "url" not in config:
            raise ValueError("JSON source requires 'data' or 'url' in config")

    elif source_type == "register":
        city = str(config.get("city") or "").strip()
        if not city:
            raise ValueError("Register source requires 'city' in config")
        if find_place(city) is None:
            raise ValueError(
                f"unknown city '{city}' - the register source names a city the site knows"
            )
        # The window is checked here, so a source that cannot read anything
        # is refused when it is written and not when it is synced.
        _since_from_config(config)
        _limit_from_config(config)
        # A limit above the bound is not read as a smaller one at the sync:
        # the operator is told about it here, where the answer can still be
        # given.
        raw_limit = config.get("limit")
        if raw_limit not in (None, ""):
            # The same reading of the limit as the read uses, so a limit that
            # slips past the bound here is the very limit the read would take.
            if _parsed_limit(raw_limit) > _MAX_REGISTER_SALES:
                raise ValueError(f"'limit' must not be more than {_MAX_REGISTER_SALES} sales")

    elif source_type == "file_upload":
        if "filename" not in config and "file_path" not in config:
            raise ValueError("File upload source requires 'filename' in config")
        # Validate Excel file extensions
        from pathlib import Path

        filename = config.get("filename") or config.get("file_path", "")
        suffix = Path(filename).suffix.lower()
        excel_extensions = {".xlsx", ".xls", ".ods"}
        if suffix in excel_extensions and "record_count" not in config:
            # Excel uploads don't require record_count upfront
            pass


def _validate_url_no_ssrf(url: str) -> None:
    """Validate that a URL does not target internal/private networks (SSRF protection)."""
    from urllib.parse import urlparse

    from utils.web_fetch import _hostname_resolves_to_public_ip

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https URLs are allowed")
    hostname = parsed.hostname
    if not hostname:
        raise ValueError("Invalid URL: no hostname")
    if not _hostname_resolves_to_public_ip(hostname):
        raise ValueError("URL hostname resolves to a private/internal address — not allowed")


def _pinned_public_target(url: str) -> tuple[str, dict[str, str], dict[str, str]]:
    """The URL rewritten to the one public address it was checked against.

    Checking a hostname and then handing the URL to an HTTP client resolves
    the name twice: a name that answers a public address to the check and a
    private one to the client (DNS rebinding) passes the check and reaches the
    internal network. So the name is resolved once, every address it returns
    must be public, and the request goes to that address. The original name
    travels in the Host header and as the TLS server name, so the server sees
    the host it was asked for and the certificate is still verified against it.

    Returns the pinned URL, the headers and the client extensions to send.
    """
    import ipaddress
    import socket
    from urllib.parse import urlparse, urlunparse

    from utils.web_fetch import _is_public_ip

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https URLs are allowed")
    hostname = parsed.hostname
    if not hostname:
        raise ValueError("Invalid URL: no hostname")
    try:
        infos = socket.getaddrinfo(hostname, parsed.port, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise LookupError("URL hostname does not resolve") from exc
    addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    if not addresses or not all(_is_public_ip(address) for address in addresses):
        raise ValueError("URL hostname resolves to a private/internal address — not allowed")

    address = addresses[0]
    host = f"[{address}]" if address.version == 6 else str(address)
    netloc = f"{host}:{parsed.port}" if parsed.port else host
    pinned = urlunparse(parsed._replace(netloc=netloc))
    host_header = f"{hostname}:{parsed.port}" if parsed.port else hostname
    return pinned, {"Host": host_header}, {"sni_hostname": hostname}


def _since_from_config(config: dict[str, Any]) -> Optional[date]:
    """The oldest sale a source reads, as the config names it."""
    raw = config.get("since")
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw))
    except ValueError as exc:
        raise ValueError(f"'since' is not a date: {raw}") from exc


def _parsed_limit(raw: Any) -> int:
    """The number of sales a limit names, as a whole number.

    A limit reaches the config as a number or as the text of one, and the
    text may be the text of a whole number written as a decimal ("100.0").
    A limit that is not a whole number of sales is refused by name: half a
    sale is not a sale, and a limit that is quietly rounded is a limit the
    operator did not write.
    """
    if isinstance(raw, bool):
        raise ValueError(f"'limit' is not a number: {raw}")
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        if not math.isfinite(raw):
            raise ValueError(f"'limit' is not a number: {raw}")
        if raw != int(raw):
            raise ValueError(f"'limit' is not a whole number of sales: {raw}")
        return int(raw)

    text = str(raw).strip()
    try:
        return int(text)
    except ValueError:
        pass
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError(f"'limit' is not a number: {raw}") from exc
    if not math.isfinite(value):
        raise ValueError(f"'limit' is not a number: {raw}")
    if value != int(value):
        raise ValueError(f"'limit' is not a whole number of sales: {raw}")
    return int(value)


def _limit_from_config(config: dict[str, Any]) -> int:
    """How many sales a source reads, as the config names it.

    The read is bounded: a source that asks for every sale of a busy city
    would hold ten thousand listings in the memory of the deployment at
    once. A limit above the bound is not honoured - the read takes the most
    recent sales up to the bound - and a source that names one is refused
    when it is written, so the operator hears about it there and not in the
    middle of a run nobody is watching.
    """
    raw = config.get("limit")
    if raw is None or raw == "":
        return min(settings.max_properties, _MAX_REGISTER_SALES)
    limit = _parsed_limit(raw)
    if limit <= 0:
        raise ValueError("'limit' must be a positive number of sales")
    return min(limit, _MAX_REGISTER_SALES)
