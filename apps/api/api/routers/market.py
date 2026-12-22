"""Market analytics API endpoints.

Task #38: Price History & Trends
"""

import logging
import statistics
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from agents.search_criteria import fold
from analytics.market_insights import MarketInsights
from api.deps.auth import get_current_active_user
from core.security_utils import sanitize_for_log
from data.schemas import Property, PropertyCollection
from db.database import get_db
from db.models import User
from db.repositories import PriceSnapshotRepository
from db.schemas import (
    AreaComparisonResponse,
    AreaInsightsResponse,
    IntervalType,
    MarketIndicatorsResponse,
    MarketListingType,
    MarketTrendPoint,
    MarketTrendsResponse,
    PriceHistoryResponse,
    PriceSnapshotResponse,
)
from utils.property_cache import load_collection
from utils.response_cache import cached_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/market", tags=["Market Analytics"])


def _get_vector_store(request: Request):
    """Get vector store from app state."""
    return getattr(request.app.state, "vector_store", None)


@router.get(
    "/price-history/{property_id}",
    response_model=PriceHistoryResponse,
    summary="Get price history for a property",
    description="Get historical price snapshots for a specific property.",
)
async def get_price_history(
    property_id: str,
    limit: int = Query(default=100, ge=1, le=1000, description="Maximum snapshots to return"),
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> PriceHistoryResponse:
    """Get price history for a property."""
    repo = PriceSnapshotRepository(session)
    snapshots = await repo.get_by_property(property_id, limit=limit)
    total = await repo.count_for_property(property_id)

    if not snapshots:
        return PriceHistoryResponse(
            property_id=property_id,
            snapshots=[],
            total=0,
            trend="insufficient_data",
        )

    # Calculate trend (snapshots are ordered by recorded_at desc)
    first = snapshots[-1] if snapshots else None  # Oldest
    last = snapshots[0] if snapshots else None  # Newest

    price_change_percent = None
    trend = "stable"

    if first and last and first.price > 0:
        price_change_percent = ((last.price - first.price) / first.price) * 100
        if abs(price_change_percent) < 2:
            trend = "stable"
        elif price_change_percent > 0:
            trend = "increasing"
        else:
            trend = "decreasing"

    return PriceHistoryResponse(
        property_id=property_id,
        snapshots=[PriceSnapshotResponse.model_validate(s) for s in snapshots],
        total=total,
        current_price=last.price if last else None,
        first_recorded=first.recorded_at if first else None,
        last_recorded=last.recorded_at if last else None,
        price_change_percent=price_change_percent,
        trend=trend,
    )


ListingTypeQuery = Query(
    default="sale",
    description="The market to read: sale prices or monthly rents, never both together",
)


def _market_listings(listing_type: str) -> list[Property]:
    """The catalogue's listings of one market (sale or rent)."""
    collection = load_collection()
    if not collection or not collection.properties:
        return []
    return [
        prop
        for prop in collection.properties
        if str(getattr(prop.listing_type, "value", prop.listing_type)).lower() == listing_type
    ]


def _all_cities() -> dict[str, str]:
    """Folded name -> the catalogue's spelling, over every listing type."""
    collection = load_collection()
    if not collection or not collection.properties:
        return {}
    return {fold(prop.city): prop.city for prop in collection.properties if prop.city}


def _resolve_city(city: str) -> str:
    """The catalogue's own spelling of a city, or 404 when it holds none."""
    found = _all_cities().get(fold(city.strip()))
    if found is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"The catalogue holds no listings in {city}.",
        )
    return found


def _in_area(
    listings: list[Property], city: Optional[str], district: Optional[str]
) -> list[Property]:
    """The listings of a city and, when asked, of one of its districts."""
    if city:
        listings = [p for p in listings if p.city == city]
    if district:
        wanted = fold(district.strip())
        in_district = [
            p for p in listings if fold(str(p.district or p.neighborhood or "")) == wanted
        ]
        if not in_district and not any(
            fold(str(p.district or p.neighborhood or "")) == wanted
            for p in (
                load_collection() or PropertyCollection(properties=[], total_count=0)
            ).properties
            if not city or p.city == city
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"The catalogue holds no listings in the district {district}.",
            )
        listings = in_district
    return listings


def _insights(listings: list[Property], listing_type: str) -> MarketInsights:
    return MarketInsights(
        PropertyCollection(properties=listings, total_count=len(listings)),
        listing_type=listing_type,
    )


def _price_history(
    listings: list[Property], listing_type: str, interval: IntervalType, months_back: int
) -> list[MarketTrendPoint]:
    """The prices of a market, period by period."""
    historical = _insights(listings, listing_type).get_historical_price_trends(
        interval=interval, months_back=months_back
    )
    return [
        MarketTrendPoint(
            period=point.period,
            start_date=point.start_date,
            end_date=point.end_date,
            average_price=point.average_price,
            median_price=point.median_price,
            volume=point.volume,
            avg_price_per_sqm=point.avg_price_per_sqm,
            currency=point.currency,
        )
        for point in historical
    ]


# A period under this many listings has a median, and not one to compare on.
MIN_PERIOD_LISTINGS = 5


def _trend_over_time(points: list[MarketTrendPoint]) -> tuple[str, Optional[float], str]:
    """The direction, the change in percent and the confidence of a series.

    The last period is compared with the first. A trend is a change over time,
    so one period has none, however many listings it holds: the demo once
    said "+66%, high confidence" about a single month.
    """
    periods = [p for p in points if p.volume >= MIN_PERIOD_LISTINGS and p.median_price]
    if len(periods) < 2:
        return "insufficient_data", None, "low"
    first, last = periods[0], periods[-1]
    change = (last.median_price - first.median_price) / first.median_price * 100
    direction = "stable" if abs(change) < 2 else "increasing" if change > 0 else "decreasing"
    thinnest = min(p.volume for p in periods)
    if len(periods) >= 6 and thinnest >= 20:
        confidence = "high"
    elif len(periods) >= 3 and thinnest >= 10:
        confidence = "medium"
    else:
        confidence = "low"
    return direction, change, confidence


@router.get(
    "/trends",
    response_model=MarketTrendsResponse,
    summary="Get market trend data",
    description=(
        "Prices by city/district over time, for one market (sale or rent). An "
        "unknown city or district answers 404; too few listings answer "
        "insufficient_data, never a made-up trend."
    ),
)
@cached_response(ttl_seconds=3600)  # Cache for 1 hour
async def get_market_trends(
    request: Request,
    city: Optional[str] = Query(default=None, description="Filter by city"),
    district: Optional[str] = Query(default=None, description="Filter by district"),
    interval: IntervalType = Query(default="month", description="Interval: month, quarter, year"),
    months_back: int = Query(default=12, ge=1, le=60, description="Months of history"),
    listing_type: MarketListingType = ListingTypeQuery,
) -> MarketTrendsResponse:
    """Get market trend data."""
    city_name = _resolve_city(city) if city else None
    listings = _in_area(_market_listings(listing_type), city_name, district)

    empty = MarketTrendsResponse(
        city=city_name,
        district=district,
        interval=interval,
        data_points=[],
        trend_direction="insufficient_data",
        confidence="low",
        listing_type=listing_type,
        sample_size=len(listings),
    )
    if not listings:
        return empty

    try:
        data_points = _price_history(listings, listing_type, interval, months_back)
    except Exception as exc:  # noqa: BLE001 - the page says "not enough data"
        logger.warning("Market trends could not be computed: %s", sanitize_for_log(exc))
        return empty

    direction, change_percent, confidence = _trend_over_time(data_points)
    return MarketTrendsResponse(
        city=city_name,
        district=district,
        interval=interval,
        data_points=data_points,
        trend_direction=direction,
        change_percent=change_percent,
        confidence=confidence,
        listing_type=listing_type,
        sample_size=len(listings),
    )


def _rank_areas(listings: list[Property], by_district: bool) -> list[dict[str, Any]]:
    """Areas ranked by their median price, with the sample each is read from."""
    groups: dict[str, list[float]] = {}
    for prop in listings:
        name = (prop.district or prop.neighborhood) if by_district else prop.city
        if name and prop.price:
            groups.setdefault(str(name), []).append(float(prop.price))
    ranked = [
        {"name": name, "median_price": float(statistics.median(prices)), "count": len(prices)}
        for name, prices in groups.items()
    ]
    return sorted(ranked, key=lambda area: (-area["median_price"], area["name"]))


@router.get(
    "/indicators",
    response_model=MarketIndicatorsResponse,
    summary="Get market indicators",
    description=(
        "Market health for one market (sale or rent). What is not measured "
        "answers null, never zero or stable."
    ),
)
@cached_response(ttl_seconds=1800)  # Cache for 30 minutes
async def get_market_indicators(
    request: Request,
    city: Optional[str] = Query(default=None, description="Filter by city"),
    listing_type: MarketListingType = ListingTypeQuery,
    session: AsyncSession = Depends(get_db),
) -> MarketIndicatorsResponse:
    """Get market indicators."""
    city_name = _resolve_city(city) if city else None
    listings = _in_area(_market_listings(listing_type), city_name, None)

    # Price drops come from the price snapshots; a failure is "not measured".
    price_drops_7d: Optional[int]
    try:
        drops = await PriceSnapshotRepository(session).get_properties_with_price_drops(
            threshold_percent=5.0,
            days_back=7,
        )
        price_drops_7d = len(drops)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Price drops could not be read: %s", sanitize_for_log(exc))
        price_drops_7d = None

    overall_trend = "insufficient_data"
    if listings:
        try:
            # The same series the chart draws, so the two never disagree.
            direction, _, _ = _trend_over_time(_price_history(listings, listing_type, "month", 12))
            overall_trend = {
                "increasing": "rising",
                "decreasing": "falling",
                "stable": "stable",
            }.get(direction, "insufficient_data")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Market trend could not be computed: %s", sanitize_for_log(exc))

    ranked = _rank_areas(listings, by_district=city_name is not None)
    return MarketIndicatorsResponse(
        city=city_name,
        overall_trend=overall_trend,
        total_listings=len(listings),
        # The catalogue keeps no history of when a listing first appeared.
        new_listings_7d=None,
        price_drops_7d=price_drops_7d,
        hottest_districts=ranked[:5],
        coldest_districts=list(reversed(ranked[-5:])) if len(ranked) > 5 else [],
        listing_type=listing_type,
        sample_size=len(listings),
    )


def _area_response(
    insights: MarketInsights,
    city: str,
    district: Optional[str],
    listing_type: str,
) -> AreaInsightsResponse:
    location = None if insights.df.empty else insights.get_location_insights(city)
    if location is None:
        # The area exists but holds no listing of this market.
        return AreaInsightsResponse(
            city=city, district=district, property_count=0, listing_type=listing_type
        )
    return AreaInsightsResponse(
        city=location.city,
        district=district,
        property_count=location.property_count,
        avg_price=location.avg_price,
        median_price=location.median_price,
        avg_price_per_sqm=location.avg_price_per_sqm,
        most_common_room_count=location.most_common_room_count,
        amenity_availability=location.amenity_availability,
        price_comparison=location.price_comparison,
        currency=location.currency,
        listing_type=listing_type,
    )


@router.get(
    "/compare",
    response_model=AreaComparisonResponse,
    summary="Compare two areas",
    description=(
        "Compare two cities side by side, in one market (sale or rent). An "
        "unknown city answers 404."
    ),
)
@cached_response(ttl_seconds=3600)  # Cache for 1 hour
async def compare_areas(
    request: Request,
    city1: str = Query(..., description="First city to compare"),
    city2: str = Query(..., description="Second city to compare"),
    listing_type: MarketListingType = ListingTypeQuery,
) -> AreaComparisonResponse:
    """Compare market metrics between two areas."""
    name1, name2 = _resolve_city(city1), _resolve_city(city2)
    listings = _market_listings(listing_type)
    insights = _insights(listings, listing_type)
    area1 = _area_response(insights, name1, None, listing_type)
    area2 = _area_response(insights, name2, None, listing_type)

    if area1.median_price is None or area2.median_price is None:
        # Nothing to compare: say so with nulls rather than with zeros.
        return AreaComparisonResponse(area1=area1, area2=area2)

    difference = float(area1.median_price) - float(area2.median_price)
    return AreaComparisonResponse(
        area1=area1,
        area2=area2,
        price_difference=difference,
        price_difference_percent=(
            difference / float(area2.median_price) * 100 if area2.median_price else None
        ),
        cheaper_area=name1 if area1.median_price < area2.median_price else name2,
        more_properties_area=name1 if area1.property_count > area2.property_count else name2,
    )


@router.get(
    "/area/{city}",
    response_model=AreaInsightsResponse,
    summary="Get insights for a single area",
    description=(
        "Market insights for one city (optionally one of its districts), in "
        "one market (sale or rent). An unknown city or district answers 404."
    ),
)
@cached_response(ttl_seconds=3600)  # Cache for 1 hour
async def get_area_insights(
    city: str,
    request: Request,
    district: Optional[str] = Query(default=None, description="Limit to one district"),
    listing_type: MarketListingType = ListingTypeQuery,
) -> AreaInsightsResponse:
    """Get detailed market insights for a specific area."""
    name = _resolve_city(city)
    listings = _in_area(_market_listings(listing_type), name, district)
    return _area_response(_insights(listings, listing_type), name, district, listing_type)
