"""The test of a data source: a connection that is checked without being saved."""

import logging
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.models import DataSourceTestRequest, DataSourceTestResponse
from data.places import find_place
from data.rcn.rcn_models import normalize_text
from db.database import get_db

from ._router import router
from .config import _refuse_unusable_config

logger = logging.getLogger("api.routers.data_sources")


@router.post("/test", response_model=DataSourceTestResponse)
async def test_data_source(
    data: DataSourceTestRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DataSourceTestResponse:
    """Test a data source connection without saving."""
    from . import _test_register_source

    try:
        _refuse_unusable_config(data.source_type.value, data.config)

        # Test based on source type
        if data.source_type.value == "url":
            return await _test_url_source(data.config)
        elif data.source_type.value == "portal_api":
            return await _test_portal_source(data.config)
        elif data.source_type.value == "json":
            return await _test_json_source(data.config)
        elif data.source_type.value == "file_upload":
            # File uploads are validated at upload time
            return DataSourceTestResponse(
                success=True,
                message="File upload source configuration is valid",
                details={"type": "file_upload"},
            )
        elif data.source_type.value == "register":
            return await _test_register_source(data.config, db)
        else:
            return DataSourceTestResponse(
                success=False,
                message=f"Unknown source type: {data.source_type}",
                details=None,
            )
    except ValueError as e:
        return DataSourceTestResponse(success=False, message=str(e), details=None)
    except Exception as e:
        logger.exception("Error testing data source")
        return DataSourceTestResponse(success=False, message=f"Test failed: {e}", details=None)


async def _test_url_source(config: dict[str, Any]) -> DataSourceTestResponse:
    """Test a URL-based data source."""
    import httpx

    from .config import _pinned_public_target

    url = config.get("url", "")
    # Resolved once and pinned: the request goes to the very address that was
    # checked, so a name that rebinds to a private address cannot be reached.
    try:
        pinned_url, headers, extensions = _pinned_public_target(url)
    except LookupError as exc:
        # A name that does not resolve is a connection failure, not a refusal.
        return DataSourceTestResponse(
            success=False, message=f"Connection error: {exc}", details=None
        )
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
            response = await client.head(pinned_url, headers=headers, extensions=extensions)
            response.raise_for_status()

        return DataSourceTestResponse(
            success=True,
            message="URL is accessible",
            details={
                "url": url,
                "status_code": response.status_code,
                "content_type": response.headers.get("content-type", "unknown"),
            },
        )
    except httpx.HTTPStatusError as e:
        return DataSourceTestResponse(
            success=False,
            message=f"HTTP error: {e.response.status_code}",
            details={"url": url, "status_code": e.response.status_code},
        )
    except httpx.RequestError as e:
        return DataSourceTestResponse(success=False, message=f"Connection error: {e}", details=None)


async def _test_portal_source(config: dict[str, Any]) -> DataSourceTestResponse:
    """Test a portal API data source."""
    from data.adapters.registry import AdapterRegistry

    portal_name = config.get("portal", "")
    available_adapters = AdapterRegistry.list_adapters()

    if portal_name not in available_adapters:
        return DataSourceTestResponse(
            success=False,
            message=f"Unknown portal: {portal_name}",
            details={"available_portals": available_adapters},
        )

    # Instantiate adapter and test connectivity
    try:
        adapter = AdapterRegistry.get_adapter(portal_name, api_key=config.get("api_key"))
        if not adapter:
            return DataSourceTestResponse(
                success=False,
                message=f"Adapter not found for portal: {portal_name}",
                details={"available_portals": available_adapters},
            )

        # Use health check if available, otherwise check adapter attributes
        if hasattr(adapter, "health_check"):
            healthy = await adapter.health_check()
            if healthy:
                return DataSourceTestResponse(
                    success=True,
                    message=f"Portal '{portal_name}' connection successful",
                    details={"portal": portal_name, "available_adapters": available_adapters},
                )
            else:
                return DataSourceTestResponse(
                    success=False,
                    message=f"Portal '{portal_name}' health check failed",
                    details={"portal": portal_name},
                )

        # Fallback: adapter exists but has no health_check — consider it available
        return DataSourceTestResponse(
            success=True,
            message=f"Portal '{portal_name}' is available (no health check method)",
            details={"portal": portal_name, "available_adapters": available_adapters},
        )
    except Exception as e:
        return DataSourceTestResponse(
            success=False,
            message=f"Error testing portal '{portal_name}': {e}",
            details={"portal": portal_name},
        )


async def _test_json_source(config: dict[str, Any]) -> DataSourceTestResponse:
    """Test a JSON data source."""
    import json

    if "data" in config:
        try:
            # Validate JSON structure
            data = config["data"]
            if isinstance(data, str):
                json.loads(data)
            elif not isinstance(data, (dict, list)):
                raise ValueError("Data must be a JSON object or array")

            return DataSourceTestResponse(
                success=True,
                message="JSON data is valid",
                details={"type": "inline", "structure": type(data).__name__},
            )
        except json.JSONDecodeError as e:
            return DataSourceTestResponse(success=False, message=f"Invalid JSON: {e}", details=None)

    elif "url" in config:
        return await _test_url_source({"url": config["url"]})

    return DataSourceTestResponse(success=False, message="No data or URL provided", details=None)


async def _test_register_source(config: dict[str, Any], db: AsyncSession) -> DataSourceTestResponse:
    """What the register holds for a city - counted from the stored sales.

    The register is read by the ingest, so the test of a source of that kind
    is the number of sales the deployment has already stored: a source with
    no sales behind it would sync nothing.
    """
    from . import count_transactions

    city = str(config.get("city") or "").strip()
    place = find_place(city)
    if place is None:
        raise ValueError(f"unknown city '{city}' - the register source names a city the site knows")

    sales = await count_transactions(db, city_norm=normalize_text(place.register_city))
    return DataSourceTestResponse(
        success=True,
        message=f"The register holds {sales} registered sale(s) of {place.name}.",
        details={"city": place.name, "sales": sales},
    )
