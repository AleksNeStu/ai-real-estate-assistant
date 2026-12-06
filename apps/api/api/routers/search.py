import asyncio
import hashlib
import json
import logging
import math
from typing import Annotated, Optional, cast

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from agents.search_criteria import ParsedSearch, parse_search_query
from api.dependencies import get_vector_store
from api.deps.auth import get_optional_user
from api.models import (
    RankingExplanation,
    SearchParsed,
    SearchRequest,
    SearchResponse,
    SearchResultItem,
    SortField,
)
from api.routers.catalogue import catalogue_city_names
from core.circuit_breaker import ServiceDegradedError, get_breaker
from core.security_utils import sanitize_for_log
from data.schemas import Property, normalize_property_metadata
from db.database import get_db
from db.models import User
from services.personalization_service import PersonalizationService
from services.ranking_explainer import create_ranking_explainer
from utils.sanitization import sanitize_search_query
from vector_store.chroma_store import ChromaPropertyStore

# Configure logger
logger = logging.getLogger(__name__)

router = APIRouter(tags=["Search"])

# Polygon validation constants
POLYGON_MAX_VERTICES = 100
POLYGON_MAX_AREA_SQKM = 10000  # ~100km radius max


def _fields_that_failed(error: ValidationError) -> set[str]:
    """
    The metadata fields that made a Property invalid.

    Only optional fields are reported: without a city there is nothing to
    show, so such a row is skipped rather than patched.
    """
    fields: set[str] = set()
    for detail in error.errors():
        location = detail.get("loc") or ()
        if not location:
            continue
        name = str(location[0])
        if name == "city":
            continue
        fields.add(name)
    return fields


def _validate_polygon(polygon: list[list[float]] | list[list[list[float]]]) -> Optional[str]:
    """
    Validate polygon for search operations.
    Returns error message if invalid, None if valid.
    """
    if not polygon or len(polygon) == 0:
        return "Polygon coordinates are empty"

    # Get the outer ring. The polygon arrives either as one ring of
    # [lon, lat] pairs - what the search page sends - or as GeoJSON rings.
    outer_ring = cast(
        list[list[float]],
        polygon[0] if polygon and polygon[0] and isinstance(polygon[0][0], list) else polygon,
    )
    if not outer_ring or len(outer_ring) < 3:
        return "Polygon must have at least 3 vertices"

    vertex_count = len(outer_ring)
    if vertex_count > POLYGON_MAX_VERTICES:
        return f"Polygon has too many vertices ({vertex_count}, max {POLYGON_MAX_VERTICES})"

    # Calculate approximate area using spherical excess formula
    area = 0.0
    earth_radius_km = 6371.0
    n = len(outer_ring)

    for i in range(n):
        j = (i + 1) % n
        lat1 = math.radians(outer_ring[i][1])
        lat2 = math.radians(outer_ring[j][1])
        lon_diff = math.radians(outer_ring[j][0] - outer_ring[i][0])
        area += lon_diff * (2 + math.sin(lat1) + math.sin(lat2))

    area = abs(area * earth_radius_km * earth_radius_km / 2)

    if area > POLYGON_MAX_AREA_SQKM:
        return f"Polygon area too large ({int(area)} km², max {POLYGON_MAX_AREA_SQKM} km²)"

    return None


def _convert_explanation_to_response(
    explanation,
) -> RankingExplanation:
    """Convert RankingExplanation dataclass to Pydantic model."""
    from api.models import ScoreComponent

    components = [
        ScoreComponent(
            name=c.name,
            value=c.value,
            weight=c.weight,
            contribution=c.contribution,
            description=c.description,
        )
        for c in explanation.components
    ]

    return RankingExplanation(
        property_id=explanation.property_id,
        final_score=explanation.final_score,
        rank=explanation.rank,
        semantic_score=explanation.semantic_score,
        keyword_score=explanation.keyword_score,
        hybrid_score=explanation.hybrid_score,
        exact_match_boost=explanation.exact_match_boost,
        metadata_match_boost=explanation.metadata_match_boost,
        quality_boost=explanation.quality_boost,
        personalization_boost=explanation.personalization_boost,
        diversity_penalty=explanation.diversity_penalty,
        components=components,
    )


_PARSED_FILTER_KEYS = ("city", "min_price", "max_price", "rooms", "property_type", "listing_type")


async def _apply_query_criteria(
    store: ChromaPropertyStore, request_body: SearchRequest, query: str
) -> tuple[Optional[dict], ParsedSearch]:
    """Read the query's own criteria and merge them into the request's filters.

    A filter the page sent explicitly wins over what the text says. A drawn
    area or a point replaces the place in the text, so no place is read then.
    """
    filters = dict(request_body.filters or {})
    known_cities = await asyncio.to_thread(catalogue_city_names, store)
    parsed = parse_search_query(query, known_cities)

    geo_given = bool(
        request_body.polygon or request_body.lat is not None or request_body.min_lat is not None
    )
    if geo_given or "city" in filters:
        parsed.city = None
        parsed.unmatched_location = None

    for key, value in parsed.as_filters().items():
        filters.setdefault(key, value)

    # The parsed record reports what was applied, wherever it came from.
    applied = ParsedSearch(unmatched_location=parsed.unmatched_location)
    for key in _PARSED_FILTER_KEYS:
        value = filters.get(key)
        if value is None:
            continue
        if key in ("min_price", "max_price", "rooms"):
            try:
                value = float(value)
            except (TypeError, ValueError):
                continue
        elif key == "listing_type":
            value = getattr(value, "value", value)
            if value not in ("sale", "rent"):
                continue
        else:
            value = str(getattr(value, "value", value))
        setattr(applied, key, value)
    return (filters or None), applied


@router.post("/search", response_model=SearchResponse, tags=["Search"])
async def search_properties(
    request_body: SearchRequest,
    http_request: Request,
    store: Annotated[Optional[ChromaPropertyStore], Depends(get_vector_store)],
    user: Annotated[Optional[User], Depends(get_optional_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Search for properties using semantic search and metadata filters.
    Results are cached for 5 minutes (TTL 300s).

    A signed-in buyer gets their own results: what they stated (a budget, an
    area they ruled out, a listing they disliked) steers the order, and an
    area they ruled out is not returned at all.
    """
    # The cache key. A signed-in buyer's results are THEIR results, and they
    # depend on a memory that changes: a rule the buyer states in the chat
    # must not wait for the cache to expire. So a signed-in search is not
    # cached at all - the cache serves the anonymous traffic.
    body_hash = hashlib.sha256(
        json.dumps(request_body.model_dump(), sort_keys=True, default=str).encode()
    ).hexdigest()[:16]

    # Check response cache (Task #55)
    cache = getattr(http_request.app.state, "response_cache", None)
    if cache and user is None:
        cached = await cache.get(http_request, body_hash=body_hash)
        if cached:
            response_data = cached.data
            if isinstance(response_data, dict) and "results" in response_data:
                resp = JSONResponse(content=response_data)
                resp.headers["X-Cache"] = "HIT"
                return resp

    if not store:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Search is temporarily unavailable. The property database is offline. Please try again in a moment.",
        )

    # Use circuit breaker for vector store calls (Task #96)
    breaker = get_breaker("vector_store")

    # Sanitize search query to prevent injection attacks
    try:
        sanitized_query = sanitize_search_query(request_body.query)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None

    # Validate polygon if provided
    if request_body.polygon:
        polygon_error = _validate_polygon(request_body.polygon)
        if polygon_error:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid polygon: {polygon_error}",
            )

    filters, parsed = await _apply_query_criteria(store, request_body, sanitized_query)
    parsed_model = SearchParsed(**parsed.to_dict())

    if parsed.unmatched_location:
        # The query names a place the catalogue does not hold. Listings from
        # other cities are not an answer to it: say so with an empty result.
        return SearchResponse(results=[], count=0, parsed=parsed_model)

    try:
        # Perform hybrid search (Vector + Keyword) with circuit breaker
        async def _do_search():
            # The vector store is a blocking client. A search that runs on
            # the event loop stops the whole deployment from answering
            # while it works - the demo stopped answering at all when a
            # search ran long. The work belongs in a worker thread.
            return await asyncio.to_thread(
                store.hybrid_search,
                query=sanitized_query,
                k=request_body.limit,
                filters=filters,
                alpha=request_body.alpha,
                lat=request_body.lat,
                lon=request_body.lon,
                radius_km=request_body.radius_km,
                min_lat=request_body.min_lat,
                max_lat=request_body.max_lat,
                min_lon=request_body.min_lon,
                max_lon=request_body.max_lon,
                polygon=request_body.polygon,
                sort_by=request_body.sort_by.value if request_body.sort_by else None,
                sort_order=request_body.sort_order.value if request_body.sort_order else None,
            )

        try:
            results = await breaker.call(_do_search)
        except ServiceDegradedError as e:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Search is temporarily degraded: {e}. Please retry in a moment.",
            ) from e

        # The buyer's own words steer their results: a stated budget narrows
        # the price range, an area they ruled out is not returned at all, and
        # a listing they liked weighs more than the rest. An anonymous
        # visitor gets the catalogue as it is.
        if user is not None:
            try:
                results = await PersonalizationService(session).apply_personalization_to_results(
                    results,
                    user.id,
                    # A buyer who asked for "cheapest first" gets the cheapest
                    # first: their own rules still remove what they ruled out,
                    # but they do not overrule the sort they asked for. The
                    # DEFAULT sort is relevance - and relevance is exactly
                    # what the buyer's own rules are allowed to steer.
                    keep_order=bool(
                        request_body.sort_by and request_body.sort_by != SortField.RELEVANCE
                    ),
                )
            except Exception as e:  # noqa: BLE001 - the search must not fail
                logger.warning(
                    "Personalization failed, returning the plain results: %s", sanitize_for_log(e)
                )

        # Generate explanations if requested
        explanations = []
        if request_body.include_explanation:
            explainer = create_ranking_explainer()
            explanations = await asyncio.to_thread(
                explainer.explain_results,
                results=results,
                query=sanitized_query,
                user_criteria=filters,
            )

        items = []
        for idx, (doc, score) in enumerate(results):
            try:
                # Document metadata contains property fields
                # We need to handle potential data inconsistencies
                metadata = doc.metadata.copy()

                # Ensure 'id' is present (sometimes stored as doc-id in Chroma)
                if "id" not in metadata:
                    metadata["id"] = "unknown"

                # 'rooms' might be stored as float in Chroma metadata
                # (no int type support sometimes)
                # Pydantic handles this conversion usually

                # Construct Property model
                # The vector store stores the coordinates as `lat`/`lon`; the
                # schema names them `latitude`/`longitude`.
                normalized = normalize_property_metadata(metadata)

                try:
                    prop = Property.model_validate(normalized)
                except ValidationError as e:
                    # A listing must not disappear because one optional field
                    # is broken: drop the fields that failed and show the rest.
                    broken = _fields_that_failed(e)
                    if not broken:
                        raise
                    logger.warning(
                        "Dropping invalid fields %s from a search result: %s",
                        sorted(broken),
                        sanitize_for_log(e),
                    )
                    prop = Property.model_validate(
                        {k: v for k, v in normalized.items() if k not in broken}
                    )

                # Include explanation if available
                explanation_model = None
                if request_body.include_explanation and idx < len(explanations):
                    explanation_model = _convert_explanation_to_response(explanations[idx])

                items.append(
                    SearchResultItem(
                        property=prop,
                        score=score,
                        explanation=explanation_model,
                    )
                )
            except Exception as e:
                logger.warning(
                    "Failed to parse property from search result: %s", sanitize_for_log(e)
                )
                continue

        response = SearchResponse(results=items, count=len(items), parsed=parsed_model)

        # Store in cache (Task #55). A signed-in buyer's results are not
        # cached: they depend on a memory that changes.
        if cache and user is None:
            await cache.set(
                http_request,
                data=response.model_dump(mode="json"),
                status_code=200,
                body_hash=body_hash,
            )

        return response

    except HTTPException:
        # A status the router already decided on keeps it: a degraded store
        # is a 503, not a server failure.
        raise
    except Exception as e:
        logger.error("Search failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The search could not be completed. Please try again.",
        ) from e
