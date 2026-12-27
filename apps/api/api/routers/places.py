"""The place pages: what the official register holds for a city, a district or a county.

A page that says what a square metre costs somewhere, on how many registered sales and
over which period, is a page a reader can check. Which places have one is decided in
`services.register_places`.

The register knows streets, not districts, so a district's figures are the figures of the
sales registered on the streets that district stands on.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.models import (
    PlaceCatalogueResponse,
    PlaceDistrictResponse,
    PlaceFiguresResponse,
    PlaceSummaryResponse,
    ValuationComparable,
)
from api.models.valuation import (
    PlaceAccuracyResponse,
    PlaceSizeResponse,
    PlaceTownResponse,
    PlaceYearResponse,
)
from data.places import place_slug
from db.database import get_db
from services.deed_backtest import measured_in
from services.register_places import (
    PricedPlace,
    district_called,
    page_of,
    place_called,
    places_with_prices,
)

router = APIRouter(prefix="/places", tags=["Places"])


def _districts(place: PricedPlace) -> list[PlaceDistrictResponse]:
    return [
        PlaceDistrictResponse(name=district.name, slug=place_slug(district.name))
        for district in place.districts
    ]


@router.get(
    "",
    response_model=PlaceCatalogueResponse,
    summary="The places with a page of prices",
    description=(
        "The cities, towns and counties the register holds enough resales for, with the "
        "districts it covers of the big cities."
    ),
)
async def place_catalogue(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> PlaceCatalogueResponse:
    """The catalogue of places: what the sitemap and the pages link to.

    A place that is not in it has no page, so a link to it would lead to nothing.
    """
    return PlaceCatalogueResponse(
        places=[
            PlaceSummaryResponse(
                name=place.name,
                slug=place.slug,
                register_city=place.name.upper(),
                kind=place.kind,
                region=place.region,
                sales=place.sales,
                last_sale=place.last_sale,
                districts=_districts(place),
            )
            for place in await places_with_prices(session)
        ]
    )


@router.get(
    "/{city}",
    response_model=PlaceFiguresResponse,
    summary="What the register holds for a city or a county",
    description=(
        "The price a square metre costs there, the registered sales that figure is "
        "measured on, the period those sales cover and the latest of them."
    ),
)
async def city_figures(
    city: str,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> PlaceFiguresResponse:
    """What the register says about a city or a county."""
    return await _figures(city, "", session)


@router.get(
    "/{city}/{district}",
    response_model=PlaceFiguresResponse,
    summary="What the register holds for a district",
    description=(
        "The price a square metre costs in a district, measured on the sales "
        "registered on the streets that district stands on."
    ),
)
async def district_figures(
    city: str,
    district: str,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> PlaceFiguresResponse:
    """What the register says about a district of a city."""
    return await _figures(city, district, session)


def _no_page() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="The register holds too few sales for a page of this place, or none.",
    )


async def _figures(city: str, district: str, session: AsyncSession) -> PlaceFiguresResponse:
    """The figures of a place, read from the register."""
    place = await place_called(session, city)
    part = district_called(place, district) if place and district else None
    if place is None or (district and part is None):
        raise _no_page()

    page = await page_of(session, place, part)
    figures = page.figures
    if not figures.has_figures:
        raise _no_page()
    accuracy = measured_in(place.county)
    return PlaceFiguresResponse(
        place=place.name,
        slug=place.slug,
        kind=place.kind,
        region=place.region,
        district=part.name if part else "",
        district_slug=place_slug(part.name) if part else "",
        streets=list(part.streets) if part else [],
        median_price_per_sqm=figures.median_price_per_sqm,
        first_quartile_price_per_sqm=figures.first_quartile_price_per_sqm,
        third_quartile_price_per_sqm=figures.third_quartile_price_per_sqm,
        confidence=figures.confidence,
        sample_size=figures.sample_size,
        registered_count=figures.registered_count,
        comparison_area=figures.comparison_area,
        period_start=figures.period_start,
        period_end=figures.period_end,
        notes=figures.notes,
        comparables=[
            ValuationComparable(
                address=sale.address,
                area_sqm=sale.area_sqm,
                price=sale.price,
                price_per_sqm=sale.price_per_sqm,
                transaction_date=sale.transaction_date.isoformat(),
                rooms=sale.rooms,
                floor=sale.floor,
                deed_reference=sale.deed_reference,
            )
            for sale in figures.comparables
        ],
        districts=_districts(place),
        by_size=[PlaceSizeResponse.model_validate(size) for size in figures.by_size],
        by_year=[PlaceYearResponse.model_validate(year) for year in figures.by_year],
        towns=[PlaceTownResponse.model_validate(town) for town in page.towns],
        county=PlaceDistrictResponse(name=page.county.name, slug=page.county.slug)
        if page.county
        else None,
        accuracy=PlaceAccuracyResponse(**accuracy) if accuracy else None,
    )
