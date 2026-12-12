"""The reading of a data source into the listings of the catalogue."""

import asyncio
import logging
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import settings
from data.places import find_place
from data.rcn.rcn_catalogue import properties_from_deeds
from data.rcn.rcn_models import normalize_text
from data.schemas import Property
from db.models import DataSourceDB
from services.property_import import (
    SUPPORTED_SUFFIXES,
    load_properties,
    properties_from_records,
    source_suffix,
)

from .config import _limit_from_config, _since_from_config

logger = logging.getLogger("api.routers.data_sources")

# The time a whole download may take - the httpx timeout is per read, so a
# server that sends a byte at a time would keep the sync open forever.
_MAX_SYNC_DOWNLOAD_SECONDS = 60


async def _collect_properties(
    ds: DataSourceDB, session: Optional[AsyncSession] = None
) -> list[Property]:
    """Read the source into properties, through the shared import chain.

    Every source type reads the same way the bulk-job import reads: the
    loaders for a file, the records for a JSON document or a portal answer.
    The register is read from the database: the ingest has already stored
    what the register published, and a source of that kind turns the stored
    sales into listings.
    """
    from . import (
        _collect_register_properties,
        _download_url,
        _validate_url_no_ssrf,
    )

    source_type = ds.source_type
    config = ds.config or {}

    if source_type == "file_upload":
        path = config.get("file_path") or config.get("filename")
        if not path:
            raise ValueError("a file_upload source needs 'file_path' in its config")
        source_path = _resolve_source_file(str(path))
        with _read_source_file(source_path) as readable:
            properties, _errors = load_properties(
                readable,
                sheet_name=config.get("sheet_name"),
                header_row=int(config.get("header_row") or 0),
                max_rows=settings.max_properties,
                source_name=ds.name,
                source_type="file_upload",
            )
        return properties

    if source_type == "url":
        url = str(config.get("url") or "")
        if not url:
            raise ValueError("a url source needs 'url' in its config")
        _validate_url_no_ssrf(url)
        payload, content_type = await _download_url(url)
        suffix = _suffix_for(url, content_type)
        if suffix == ".json":
            return properties_from_records(
                _records_from_payload(_parse_json(payload)),
                source_name=ds.name,
                source_type="url",
            )[0]
        if suffix not in SUPPORTED_SUFFIXES:
            raise ValueError(
                f"unsupported file type '{suffix}' - a url source reads "
                f"{sorted(SUPPORTED_SUFFIXES)} or .json"
            )
        return _load_downloaded_file(payload, suffix, ds)

    if source_type == "json":
        document = config.get("data")
        if document is None and config.get("url"):
            url = str(config["url"])
            _validate_url_no_ssrf(url)
            downloaded, _content_type = await _download_url(url)
            document = _parse_json(downloaded)
        if document is None:
            raise ValueError("a json source needs 'data' or 'url' in its config")
        return properties_from_records(
            _records_from_payload(document),
            source_name=ds.name,
            source_type="json",
        )[0]

    if source_type == "portal_api":
        return await _collect_portal_properties(ds, config)

    if source_type == "register":
        return await _collect_register_properties(config, session)

    raise ValueError(f"unsupported source type '{source_type}'")


async def _collect_register_properties(
    config: dict[str, Any], session: Optional[AsyncSession]
) -> list[Property]:
    """The register's own sales of one city, as listings of the catalogue.

    The sales are the ones the ingest has stored: the register itself is
    read by the ingest, and a source of this kind turns what it stored into
    listings - which are then written through the same chain every other
    source is written through.
    """
    from . import transactions_for

    if session is None:
        raise RuntimeError("a register source reads the register from the database")

    city = str(config.get("city") or "").strip()
    if not city:
        raise ValueError("a register source needs 'city' in its config")

    place = find_place(city)
    if place is None:
        raise ValueError(f"unknown city '{city}' - the register source names a city the site knows")

    deeds = await transactions_for(
        session,
        city_norm=normalize_text(place.register_city),
        since=_since_from_config(config),
        limit=_limit_from_config(config),
    )
    properties = properties_from_deeds(deeds, place)
    if not properties:
        raise ValueError(
            f"the register holds no sale of {place.name} - the ingest has to run first"
        )
    return properties


def _resolve_source_file(path: str) -> Path:
    """The file of a source - inside the directory the uploads live in.

    The config of a source is written by an operator, but the path in it
    names a file of the machine. A source may only read a file of the
    uploads directory: without that, the config is a way to ask the
    deployment whether a file is there, and to read one that is not.

    The directory is resolved against the working directory of the process,
    which is where the other upload paths of the application live
    (``uploads/avatars``, ``uploads/documents``). The boundary it draws is
    the boundary of the deployment: a source that names a file outside it
    has to be moved into it.
    """
    root = Path(settings.uploads_dir).expanduser().resolve()
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(
            "the file of the source is outside the uploads directory - "
            "put it in the uploads directory of the deployment"
        )
    if not resolved.is_file():
        raise ValueError(f"the file of the source is not there: {resolved.name}")
    return resolved


@contextmanager
def _read_source_file(path: Path):
    """The file of a source, read through a handle that cannot be swapped.

    The path was checked against the uploads directory a moment ago; a file
    that is replaced by a symlink between the check and the read would point
    somewhere else. The file is therefore opened without following a symlink
    and read through that handle, and the loader reads a copy of it.

    The copy is bounded by the same limit a download is bounded by: one
    limit for every document that enters the catalogue.
    """
    limit = settings.max_upload_bytes
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        handle = os.open(str(path), flags)
    except OSError as e:
        raise ValueError(f"the file of the source could not be read: {path.name}") from e

    try:
        with os.fdopen(handle, "rb") as source:
            payload = source.read(limit + 1)
    except OSError as e:
        raise ValueError(f"the file of the source could not be read: {path.name}") from e

    if len(payload) > limit:
        raise ValueError(f"the document is larger than the import limit ({limit} bytes)")

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=path.suffix, delete=False) as tmp:
            tmp_path = tmp.name
            tmp.write(payload)
        yield tmp_path
    finally:
        # The copy does not outlive the read - not even when the write of the
        # copy itself failed.
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)


def _load_downloaded_file(payload: bytes, suffix: str, ds: DataSourceDB) -> list[Property]:
    """Read a downloaded document through the loaders."""
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(payload)
        tmp_path = tmp.name

    try:
        properties, _errors = load_properties(
            tmp_path,
            max_rows=settings.max_properties,
            source_name=ds.name,
            source_type="url",
        )
        return properties
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def _parse_json(payload: bytes) -> Any:
    """Read a JSON document."""
    import json

    try:
        return json.loads(payload)
    except ValueError as e:
        raise ValueError("the document at the url is not JSON") from e


# The content types that name a format the loaders read. A type that is not
# here says nothing: a guess would hand a .xls or an .ods to the loader under
# the suffix of another format.
_CONTENT_TYPE_SUFFIXES = {
    "application/json": ".json",
    "text/csv": ".csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.ms-excel": ".xls",
    "application/vnd.oasis.opendocument.spreadsheet": ".ods",
}


def _suffix_for(url: str, content_type: str) -> str:
    """The suffix a downloaded document is read under.

    The url says what it is; the content type is what the server says it
    serves. The url wins: a url that ends in .csv is a csv document, and a
    server that calls a csv document json does not make it one.
    """
    return source_suffix(url) or _format_suffix(content_type)


def _format_suffix(content_type: str) -> str:
    """The file suffix a content type names - empty when it names none.

    The content type is the fallback of the url suffix, not its rival: a url
    that ends in .csv is a csv document whatever the server says it serves.
    """
    return _CONTENT_TYPE_SUFFIXES.get(content_type.split(";")[0].strip().lower(), "")


def _check_download_size(declared: str | None, received: int) -> None:
    """Refuse a document that is over the limit.

    The limit is the one the upload carries. A document that declares its
    size is refused on the declaration; one that does not is refused while
    it comes in.
    """
    limit = settings.max_upload_bytes
    if declared and declared.isdigit() and int(declared) > limit:
        raise ValueError(f"the document is larger than the import limit ({limit} bytes)")
    if received > limit:
        raise ValueError(f"the document is larger than the import limit ({limit} bytes)")


async def _download_url(url: str) -> tuple[bytes, str]:
    """Download a document, under the size limit and the time limit.

    A sync runs against a url somebody else controls, so the download is
    bounded twice: a document bigger than the limit is refused rather than
    read into the memory of the deployment, and a download that keeps
    trickling is cut off rather than held open.
    """
    import httpx

    from . import _MAX_SYNC_DOWNLOAD_SECONDS

    try:
        async with asyncio.timeout(_MAX_SYNC_DOWNLOAD_SECONDS):
            async with httpx.AsyncClient(timeout=30.0) as client:
                async with client.stream("GET", url) as response:
                    response.raise_for_status()
                    declared = response.headers.get("content-length")
                    _check_download_size(declared, 0)
                    payload = bytearray()
                    async for chunk in response.aiter_bytes():
                        # The chunk is measured before it is taken in, so a
                        # single large chunk never sits in the memory of the
                        # deployment before it is refused.
                        _check_download_size(None, len(payload) + len(chunk))
                        payload.extend(chunk)
                    return bytes(payload), response.headers.get("content-type", "")
    except TimeoutError as e:
        raise ValueError(
            f"the document took longer than {_MAX_SYNC_DOWNLOAD_SECONDS} seconds to arrive"
        ) from e


def _records_from_payload(payload: Any) -> list[dict[str, Any]]:
    """A JSON document is either a list of records or one record."""
    if isinstance(payload, list):
        return [record for record in payload if isinstance(record, dict)]
    if isinstance(payload, dict):
        return [payload]
    raise ValueError("a json source must carry a record or a list of records")


async def _collect_portal_properties(ds: DataSourceDB, config: dict[str, Any]) -> list[Property]:
    """Read a portal answer into properties, through the shared adapter."""
    from data.adapters import get_adapter
    from data.adapters.base import PortalFilter

    portal = config.get("portal")
    if not portal:
        raise ValueError("a portal_api source needs 'portal' in its config")

    adapter = get_adapter(portal)
    if adapter is None:
        raise ValueError(f"unknown portal: {portal}")

    filters = config.get("filters") or {}
    result = await asyncio.to_thread(
        adapter.fetch,
        PortalFilter(
            city=config.get("city"),
            listing_type=filters.get("listing_type", "rent"),
            limit=config.get("limit", 50),
        ),
    )
    return properties_from_records(
        [record for record in result.properties if isinstance(record, dict)],
        source_name=ds.name,
        source_type="portal_api",
    )[0]
