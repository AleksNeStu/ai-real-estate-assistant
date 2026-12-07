"""The property analysis tools: neighbourhood quality, comparison, price and location analysis, valuation, legal check, enrichment, CRM sync."""

import asyncio
import logging
import statistics
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status

from agents.services.valuation import RcnValuationProvider
from api.dependencies import (
    get_crm_connector,
    get_data_enrichment_service,
    get_legal_check_service,
    get_rcn_valuation_provider,
    get_valuation_provider,
    get_vector_store,
)
from api.models import (
    ComparedProperty,
    ComparePropertiesRequest,
    ComparePropertiesResponse,
    CompareSummary,
    CRMContactRequest,
    CRMContactResponse,
    DataEnrichmentRequest,
    DataEnrichmentResponse,
    LegalCheckRequest,
    LegalCheckResponse,
    LocationAnalysisRequest,
    LocationAnalysisResponse,
    NeighborhoodQualityResponse,
    PriceAnalysisRequest,
    PriceAnalysisResponse,
    ValuationComparable,
    ValuationRequest,
    ValuationResponse,
)
from api.routers.tools._shared import _to_float, _to_int
from config.settings import settings
from core.security_utils import sanitize_for_log
from tools.property_tools import (
    NeighborhoodQualityIndexTool,
    NeighborhoodQualityInput,
)
from vector_store.chroma_store import ChromaPropertyStore

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Tools"])


@router.post(
    "/tools/neighborhood-quality",
    response_model=NeighborhoodQualityResponse,
    tags=["Tools"],
)
async def neighborhood_quality(input_data: NeighborhoodQualityInput):
    """
    Calculate enhanced neighborhood quality index.

    Returns scores for 8 factors:
    - Core: Safety, Schools, Amenities, Walkability, Green Space
    - New: Air Quality, Noise Level, Public Transport

    Includes city comparison and nearby POIs for map visualization.
    """
    try:
        result = NeighborhoodQualityIndexTool.calculate(
            property_id=input_data.property_id,
            latitude=input_data.latitude,
            longitude=input_data.longitude,
            city=input_data.city,
            neighborhood=input_data.neighborhood,
            custom_weights=input_data.custom_weights,
            compare_to_city_average=input_data.compare_to_city_average,
            include_pois=input_data.include_pois,
        )

        # Convert tool result to response model
        return NeighborhoodQualityResponse(
            property_id=result.property_id,
            overall_score=result.overall_score,
            safety_score=result.safety_score,
            schools_score=result.schools_score,
            amenities_score=result.amenities_score,
            walkability_score=result.walkability_score,
            green_space_score=result.green_space_score,
            air_quality_score=result.air_quality_score,
            noise_level_score=result.noise_level_score,
            public_transport_score=result.public_transport_score,
            score_breakdown=result.score_breakdown,
            factor_details=result.factor_details,
            components_without_data=result.components_without_data,
            city_comparison=result.city_comparison,
            nearby_pois=result.nearby_pois,
            data_sources=result.data_sources,
            data_freshness=result.data_freshness,
            latitude=result.latitude,
            longitude=result.longitude,
            city=result.city,
            neighborhood=result.neighborhood,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Neighborhood quality calculation failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Neighborhood quality calculation failed. Please try again.",
        ) from e


@router.post(
    "/tools/compare-properties",
    response_model=ComparePropertiesResponse,
    tags=["Tools"],
)
async def compare_properties(
    request: ComparePropertiesRequest,
    store: Annotated[Optional[ChromaPropertyStore], Depends(get_vector_store)],
):
    if not store:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store unavailable",
        )

    property_ids = [pid.strip() for pid in request.property_ids if pid and pid.strip()]
    if not property_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one property_id is required",
        )

    docs = await asyncio.to_thread(store.get_properties_by_ids, property_ids)
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No properties found for provided IDs",
        )

    properties = []
    prices: List[float] = []
    for doc in docs:
        md = doc.metadata or {}
        item = ComparedProperty(
            id=str(md.get("id")) if md.get("id") is not None else None,
            price=_to_float(md.get("price")),
            price_per_sqm=_to_float(md.get("price_per_sqm")),
            city=md.get("city"),
            rooms=_to_float(md.get("rooms")),
            bathrooms=_to_float(md.get("bathrooms")),
            area_sqm=_to_float(md.get("area_sqm")),
            year_built=_to_int(md.get("year_built")),
            property_type=md.get("property_type"),
        )
        if item.price is not None:
            prices.append(item.price)
        properties.append(item)

    summary = CompareSummary(
        count=len(properties),
        min_price=min(prices) if prices else None,
        max_price=max(prices) if prices else None,
        price_difference=(max(prices) - min(prices)) if len(prices) >= 2 else None,
    )

    return ComparePropertiesResponse(properties=properties, summary=summary)


@router.post("/tools/price-analysis", response_model=PriceAnalysisResponse, tags=["Tools"])
async def price_analysis(
    request: PriceAnalysisRequest,
    store: Annotated[Optional[ChromaPropertyStore], Depends(get_vector_store)],
):
    if not store:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store unavailable",
        )

    query = request.query.strip()
    if not query:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="query is required",
        )

    results = await asyncio.to_thread(store.search, query, k=20)
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No properties found for analysis",
        )

    docs = [doc for doc, _score in results]
    prices: List[float] = []
    sqm_prices: List[float] = []
    distribution: dict[str, int] = {}

    for doc in docs:
        md = doc.metadata or {}
        raw_price = _to_float(md.get("price"))
        if raw_price is not None:
            prices.append(raw_price)
        raw_ppsqm = _to_float(md.get("price_per_sqm"))
        if raw_ppsqm is not None:
            sqm_prices.append(raw_ppsqm)

        ptype = md.get("property_type") or "Unknown"
        distribution[str(ptype)] = distribution.get(str(ptype), 0) + 1

    return PriceAnalysisResponse(
        query=query,
        count=len(docs),
        average_price=statistics.mean(prices) if prices else None,
        median_price=statistics.median(prices) if prices else None,
        min_price=min(prices) if prices else None,
        max_price=max(prices) if prices else None,
        average_price_per_sqm=statistics.mean(sqm_prices) if sqm_prices else None,
        median_price_per_sqm=statistics.median(sqm_prices) if sqm_prices else None,
        distribution_by_type=distribution,
    )


@router.post("/tools/location-analysis", response_model=LocationAnalysisResponse, tags=["Tools"])
async def location_analysis(
    request: LocationAnalysisRequest,
    store: Annotated[Optional[ChromaPropertyStore], Depends(get_vector_store)],
):
    if not store:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store unavailable",
        )

    property_id = request.property_id.strip()
    if not property_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="property_id is required",
        )

    docs = await asyncio.to_thread(store.get_properties_by_ids, [property_id])
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    md = docs[0].metadata or {}
    return LocationAnalysisResponse(
        property_id=property_id,
        city=md.get("city"),
        neighborhood=md.get("neighborhood"),
        lat=_to_float(md.get("lat")),
        lon=_to_float(md.get("lon")),
    )


@router.post("/tools/valuation", response_model=ValuationResponse, tags=["Tools"])
async def valuation(
    request: ValuationRequest,
    store: Annotated[Optional[ChromaPropertyStore], Depends(get_vector_store)],
    provider=Depends(get_valuation_provider),
    rcn_provider=Depends(get_rcn_valuation_provider),
):
    """What a flat is worth.

    An address can only be valued against the official register — the prices
    people actually paid for comparable flats, with the sales themselves
    listed — so a request that names a place is always answered from there.
    A request that names a catalogue property follows ``VALUATION_MODE``: the
    register when it says ``rcn``, the catalogue's own price per square metre
    otherwise, which is all the seeded listings can offer.
    """
    if settings.valuation_mode == "rcn" or (request.city or "").strip():
        return await _valuation_from_register(request, store, rcn_provider)

    if not store:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store unavailable",
        )
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Valuation disabled",
        )
    pid = (request.property_id or "").strip()
    if not pid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="property_id is required",
        )
    docs = await asyncio.to_thread(store.get_properties_by_ids, [pid])
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )
    md = docs[0].metadata or {}
    _refuse_a_rental(md)
    area = md.get("area_sqm")
    price_per_sqm = md.get("price_per_sqm")
    value = provider.estimate_value({"area": area, "price_per_sqm": price_per_sqm})
    return ValuationResponse(
        property_id=pid,
        estimated_value=value,
        currency=str(md.get("currency") or "PLN"),
        source="listing",
        sample_size=1,
        comparison_area=str(md.get("district") or md.get("city") or "") or None,
        notes=[
            "Read from this listing's own asking price per square metre - "
            "no comparable sale was read."
        ],
    )


_RENTAL_TYPES = {"rent", "room", "sublease"}


def _refuse_a_rental(metadata: dict) -> None:
    """A monthly rent is not a price: a rental listing has no sale value to estimate."""
    kind = str(metadata.get("listing_type") or "").strip().lower()
    if kind in _RENTAL_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "This listing is a rental: its price is a monthly rent, so it "
                "cannot be valued as a sale. Value the flat by its address instead."
            ),
        )


async def _valuation_from_register(
    request: ValuationRequest,
    store: Optional[ChromaPropertyStore],
    provider: RcnValuationProvider,
) -> ValuationResponse:
    """Value an address from the prices people actually paid.

    The address may come with the request or be resolved from a catalogue
    property — the demo's listings know their own city and area.
    """
    city = (request.city or "").strip()
    street = (request.street or "").strip()
    area = request.area_sqm
    rooms = request.rooms
    property_id = (request.property_id or "").strip() or None

    district = ""
    if not city and property_id and store:
        docs = await asyncio.to_thread(store.get_properties_by_ids, [property_id])
        if docs:
            md = docs[0].metadata or {}
            _refuse_a_rental(md)
            city = str(md.get("city") or "").strip()
            # The district is the area the flat is compared with - it is not
            # a street, and passing it as one compared it with nothing.
            district = str(md.get("district") or md.get("neighborhood") or "").strip()
            area = area if area is not None else md.get("area_sqm")

    if not city:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="city is required to value an address against the official register",
        )

    outcome = await provider.outcome(
        {"city": city, "street": street, "district": district, "area_sqm": area, "rooms": rooms}
    )
    if outcome.estimated_value is None:
        if outcome.sample_size:
            detail = (
                f"Only {outcome.sample_size} registered sale(s) could be found to compare "
                "this address with — too few to price it."
            )
        else:
            detail = (
                "No registered sale could be found to compare this address with — "
                "the official register holds nothing for it yet."
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)

    return ValuationResponse(
        property_id=property_id,
        estimated_value=round(outcome.estimated_value, 2),
        currency="PLN",
        source=outcome.source,
        confidence=outcome.confidence,
        sample_size=outcome.sample_size,
        comparison_area=outcome.comparison_area,
        period_start=outcome.period_start,
        period_end=outcome.period_end,
        price_per_sqm_median=outcome.price_per_sqm_median,
        low=outcome.low,
        high=outcome.high,
        notes=outcome.notes,
        comparables=[ValuationComparable(**comparable) for comparable in outcome.comparables],
    )


@router.post("/tools/legal-check", response_model=LegalCheckResponse, tags=["Tools"])
async def legal_check(
    request: LegalCheckRequest,
    service=Depends(get_legal_check_service),
):
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Legal check disabled",
        )
    text = request.text.strip()
    if not text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="text is required",
        )
    result = service.analyze_contract(text)
    return LegalCheckResponse(
        risks=result.get("risks", []),
        score=float(result.get("score", 0.0)),
    )


@router.post("/tools/enrich-address", response_model=DataEnrichmentResponse, tags=["Tools"])
async def enrich_address(
    request: DataEnrichmentRequest,
    service=Depends(get_data_enrichment_service),
):
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Data enrichment disabled",
        )
    address = request.address.strip()
    if not address:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="address is required",
        )
    data = service.enrich(address)
    return DataEnrichmentResponse(address=address, data=data)


@router.post("/tools/crm-sync-contact", response_model=CRMContactResponse, tags=["Tools"])
async def crm_sync_contact(
    request: CRMContactRequest,
    connector=Depends(get_crm_connector),
):
    if connector is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="CRM connector not configured",
        )
    payload = {"name": request.name, "phone": request.phone, "email": request.email}
    cid = connector.sync_contact(payload)
    if not cid:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="CRM sync failed",
        )
    return CRMContactResponse(id=cid)
