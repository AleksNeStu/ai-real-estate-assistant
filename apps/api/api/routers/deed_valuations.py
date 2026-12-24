"""Valuations an agent makes from registered deeds, and the report a seller gets.

Every number follows from the deeds that are listed: they are computed when they are
read and are not kept anywhere. An agent who knows that a sale is not comparable leaves
it out and says why, and the reason stands in the report. Whoever has the link sees the
same as the agent.
"""

import asyncio
import json
import secrets
from dataclasses import replace
from datetime import date, timedelta
from functools import lru_cache
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_agent, refuse_a_viewer
from api.middleware.rate_limit import per_ip_route_limit
from core.text import fold
from data.rcn.counties import NAMES, county_name, without_town
from data.rcn.rcn_models import normalize_text
from db.agency_repos import AgencyRepository
from db.database import get_db
from db.models import AgentBrand, DeedValuation, User
from db.property_transaction_repo import (
    comparable_sales,
    counties_loaded,
    streets_of,
    towns_called,
    transactions_for,
)
from db.schemas.deed_valuations import (
    Accuracy,
    AccuracyResponse,
    BrandResponse,
    BrandUpdate,
    CountyAccuracy,
    CountyCoverage,
    CoverageResponse,
    DeedResponse,
    DeedValuationCreate,
    DeedValuationListResponse,
    DeedValuationResponse,
    DeedValuationSummary,
    LeftOut,
    ReportLanguage,
    SharedValuationResponse,
    ValuationFigures,
)
from services.deed_backtest import RESULT
from services.deed_valuation import (
    AREA_BAND,
    ENOUGH,
    MARKETS,
    REACH_METRES,
    WINDOW_DAYS,
    Flat,
    from_store,
    most_alike,
    street_in_register,
    to_store,
    whereabouts,
    worth,
)
from services.listing_photos import PhotoError, take_in
from services.register_towns import Town, the_town, towns_of, where
from services.valuation_pdf import valuation_pdf

router = APIRouter(tags=["Agent workspace"])

MAX_VALUATIONS = 2000
LOGO_BYTES = 5 * 1024 * 1024


def _missing(what: str = "Valuation") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")


def _refusal(code: str, message: str, http_status: int = 422, **more: Any) -> HTTPException:
    return HTTPException(http_status, {"code": code, "message": message, **more})


@lru_cache(maxsize=1)
def measured() -> Optional[dict[str, Any]]:
    """What the backtest found, or nothing where it was never run."""
    try:
        found: dict[str, Any] = json.loads(RESULT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return found if found.get("tested") else None


def _accuracy_of(valuation: DeedValuation) -> Optional[Accuracy]:
    """What was measured for valuations like this one, and for no other.

    The flats of the measurement stood on the map and were compared with resales.
    """
    if not valuation.located or valuation.market != "secondary":
        return None
    found = (measured() or {}).get("counties", {}).get(valuation.county or "")
    return Accuracy(**found) if found else None


def figures_of(valuation: DeedValuation) -> ValuationFigures:
    """The report, computed from the deeds."""
    deeds = from_store(valuation.deeds)
    answer = worth(valuation.area_sqm, deeds, valuation.left_out)
    used = set(answer.used)
    county, voivodeship = where(valuation.county or "")
    return ValuationFigures(
        city=valuation.city,
        street=valuation.street,
        number=valuation.number,
        area_sqm=valuation.area_sqm,
        market=valuation.market,
        valued_on=valuation.valued_on,
        located=valuation.located,
        estimate=answer.estimate,
        low=answer.low,
        high=answer.high,
        price_per_sqm=answer.price_per_sqm,
        used_count=len(answer.used),
        enough=ENOUGH,
        first_day=answer.first_day,
        last_day=answer.last_day,
        farthest=answer.farthest,
        deeds=[
            DeedResponse(
                **deed.__dict__, used=deed.id in used, left_out=valuation.left_out.get(deed.id)
            )
            for deed in deeds
        ],
        accuracy=_accuracy_of(valuation),
        county_name=county,
        voivodeship=voivodeship,
    )


def _response(valuation: DeedValuation) -> DeedValuationResponse:
    return DeedValuationResponse(
        **figures_of(valuation).model_dump(),
        id=valuation.id,
        share_token=valuation.share_token,
        created_at=valuation.created_at,
    )


async def _own(valuation_id: str, agent: User, session: AsyncSession) -> DeedValuation:
    """The agent's valuation. Anybody else's does not exist for them."""
    found: Optional[DeedValuation] = await session.scalar(
        select(DeedValuation).where(
            DeedValuation.id == valuation_id, DeedValuation.user_id == agent.id
        )
    )
    if found is None:
        raise _missing()
    return found


@router.get("/valuations/accuracy", response_model=AccuracyResponse, tags=["Valuation"])
async def valuation_accuracy() -> AccuracyResponse:
    """How far the estimates were from the prices that were paid, county by county."""
    found = measured()
    if found is None:
        raise _missing("Measurement")
    return AccuracyResponse(
        measured_on=found["measured_on"],
        everywhere=Accuracy(**{name: found[name] for name in Accuracy.model_fields}),
        counties=[CountyAccuracy(county=code, **one) for code, one in found["counties"].items()],
    )


@router.get(
    "/valuations/coverage",
    response_model=CoverageResponse,
    tags=["Valuation"],
    dependencies=[Depends(per_ip_route_limit(30, "register-coverage"))],
)
async def register_coverage(session: AsyncSession = Depends(get_db)) -> CoverageResponse:
    """What the register has of every county, so that an empty answer has a reason."""
    loaded, silent = await counties_loaded(session), set(without_town())
    counties = []
    for code in NAMES:
        name, (_county, voivodeship) = county_name(code), where(code)
        state = "no_town" if code in silent else "loaded" if code in loaded else "not_loaded"
        counties.append(
            CountyCoverage(code=code, name=name or "", voivodeship=voivodeship or "", state=state)
        )
    return CoverageResponse(counties=counties)


async def _town_of(body: DeedValuationCreate, city: str, session: AsyncSession) -> Optional[Town]:
    """The town the agent means. When its name does not say it, the agent is asked."""
    towns = towns_of(await towns_called(session, city))
    town = the_town(towns, body.county or "")
    if town or not towns:
        return town
    if body.street and not body.county:
        with_street = [
            one
            for one in towns
            if street_in_register(body.street, await streets_of(session, city, one.counties))
        ]
        if len(with_street) == 1:
            return with_street[0]
    choice = []
    for one in towns:
        name, voivodeship = where(one.county)
        choice.append(
            {
                "county": one.county,
                "county_name": name,
                "voivodeship": voivodeship,
                "sales": one.sales,
            }
        )
    raise _refusal("which_town", "There are several towns of this name", towns=choice)


@router.post(
    "/me/valuations",
    response_model=DeedValuationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Value a flat from registered sales",
    dependencies=[Depends(refuse_a_viewer), Depends(per_ip_route_limit(30, "deed-valuation"))],
)
async def create_valuation(
    body: DeedValuationCreate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> DeedValuationResponse:
    """Take the deeds most like the flat as they are today, and keep them with the report."""
    mine = select(func.count(DeedValuation.id)).where(DeedValuation.user_id == agent.id)
    if (await session.scalar(mine) or 0) >= MAX_VALUATIONS:
        raise _refusal("account_full", "The account has no room for more valuations")
    today = date.today()
    city = normalize_text(body.city)
    flat = Flat(
        city=body.city,
        street=body.street,
        number=body.number,
        area_sqm=body.area_sqm,
        market=body.market,
    )
    town = await _town_of(body, city, session)
    counties = town.counties if town else ()
    at = None
    street = (
        street_in_register(body.street, await streets_of(session, city, counties))
        if body.street
        else None
    )
    if street:
        flat = replace(flat, street=street)
        on_it = await transactions_for(session, city, street, limit=2000, counties=counties)
        at = whereabouts(flat, on_it)
    sales = await comparable_sales(
        session,
        city,
        since=today - timedelta(days=WINDOW_DAYS),
        until=today,
        areas=(body.area_sqm * (1 - AREA_BAND), body.area_sqm * (1 + AREA_BAND)),
        markets=[name for name, market in MARKETS.items() if market == body.market],
        around=(*at, REACH_METRES) if at else None,
        counties=counties,
    )
    deeds = await asyncio.to_thread(most_alike, flat, sales, today, at)
    filed_by = {sale.external_id: sale.teryt[:4] for sale in sales}
    valuation = DeedValuation(
        user_id=agent.id,
        **body.model_dump(exclude={"county"}),
        valued_on=today,
        county=(filed_by.get(deeds[0].id) if deeds else None) or (town.county if town else None),
        located=at is not None,
        deeds=to_store(deeds),
        left_out={},
    )
    session.add(valuation)
    await session.commit()
    return _response(valuation)


@router.get(
    "/me/valuations", response_model=DeedValuationListResponse, summary="List my valuations"
)
async def list_valuations(
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> DeedValuationListResponse:
    mine = DeedValuation.user_id == agent.id
    rows = await session.scalars(
        select(DeedValuation)
        .where(mine)
        .order_by(DeedValuation.created_at.desc(), DeedValuation.id)
        .limit(limit)
        .offset(offset)
    )
    total = await session.scalar(select(func.count(DeedValuation.id)).where(mine)) or 0
    return DeedValuationListResponse(
        items=[
            DeedValuationSummary(
                id=row.id,
                city=row.city,
                street=row.street,
                number=row.number,
                area_sqm=row.area_sqm,
                market=row.market,
                valued_on=row.valued_on,
                estimate=worth(row.area_sqm, from_store(row.deeds), row.left_out).estimate,
                shared=row.share_token is not None,
                created_at=row.created_at,
            )
            for row in rows
        ],
        total=total,
    )


@router.get(
    "/me/valuations/{valuation_id}",
    response_model=DeedValuationResponse,
    summary="Get a valuation",
)
async def get_valuation(
    valuation_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> DeedValuationResponse:
    return _response(await _own(valuation_id, agent, session))


@router.delete(
    "/me/valuations/{valuation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a valuation",
    dependencies=[Depends(refuse_a_viewer)],
)
async def delete_valuation(
    valuation_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Its link stops working at once."""
    await session.delete(await _own(valuation_id, agent, session))
    await session.commit()


@router.put(
    "/me/valuations/{valuation_id}/left-out/{deed_id}",
    response_model=DeedValuationResponse,
    summary="Leave a deed out, and say why",
    dependencies=[Depends(refuse_a_viewer)],
)
async def leave_out(
    valuation_id: str,
    deed_id: str,
    body: LeftOut,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> DeedValuationResponse:
    """The next most alike takes its place. The reason stands in the report."""
    valuation = await _own(valuation_id, agent, session)
    if deed_id not in {deed["id"] for deed in valuation.deeds}:
        raise _missing("Deed")
    valuation.left_out = {**valuation.left_out, deed_id: body.reason}
    await session.commit()
    return _response(valuation)


@router.delete(
    "/me/valuations/{valuation_id}/left-out/{deed_id}",
    response_model=DeedValuationResponse,
    summary="Take a deed back in",
    dependencies=[Depends(refuse_a_viewer)],
)
async def take_back_in(
    valuation_id: str,
    deed_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> DeedValuationResponse:
    valuation = await _own(valuation_id, agent, session)
    valuation.left_out = {k: why for k, why in valuation.left_out.items() if k != deed_id}
    await session.commit()
    return _response(valuation)


@router.post(
    "/me/valuations/{valuation_id}/share",
    response_model=DeedValuationResponse,
    summary="Give the report a link",
    dependencies=[Depends(refuse_a_viewer)],
)
async def share_valuation(
    valuation_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> DeedValuationResponse:
    """A report has one link: asking again returns the same one."""
    valuation = await _own(valuation_id, agent, session)
    if not valuation.share_token:
        valuation.share_token = secrets.token_urlsafe(32)
        await session.commit()
    return _response(valuation)


@router.delete(
    "/me/valuations/{valuation_id}/share",
    response_model=DeedValuationResponse,
    summary="Take the link back",
    dependencies=[Depends(refuse_a_viewer)],
)
async def stop_sharing_valuation(
    valuation_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> DeedValuationResponse:
    valuation = await _own(valuation_id, agent, session)
    valuation.share_token = None
    await session.commit()
    return _response(valuation)


# The letterhead


async def _brand_of(user_id: str, session: AsyncSession) -> tuple[BrandResponse, Optional[bytes]]:
    """What the agent wrote. Until they do: their name, and the agency they are in."""
    brand = await session.get(AgentBrand, user_id)
    if brand is not None:
        shown = BrandResponse(
            company=brand.company,
            person=brand.person,
            phone=brand.phone,
            email=brand.email,
            has_logo=brand.logo is not None,
        )
        return shown, brand.logo
    user = await session.get(User, user_id)
    member = await AgencyRepository(session).membership(user_id)
    return (
        BrandResponse(
            company=member.agency.name if member else None, person=user.full_name if user else None
        ),
        None,
    )


async def _brand_to_change(agent: User, session: AsyncSession) -> AgentBrand:
    brand = await session.get(AgentBrand, agent.id)
    if brand is None:
        shown, _ = await _brand_of(agent.id, session)
        brand = AgentBrand(user_id=agent.id, company=shown.company, person=shown.person)
        session.add(brand)
    return brand


@router.get("/me/brand", response_model=BrandResponse, summary="My letterhead")
async def get_brand(
    agent: User = Depends(get_current_agent), session: AsyncSession = Depends(get_db)
) -> BrandResponse:
    return (await _brand_of(agent.id, session))[0]


@router.put(
    "/me/brand",
    response_model=BrandResponse,
    summary="Change my letterhead",
    dependencies=[Depends(refuse_a_viewer)],
)
async def update_brand(
    body: BrandUpdate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> BrandResponse:
    brand = await _brand_to_change(agent, session)
    for name, value in body.model_dump().items():
        setattr(brand, name, value)
    await session.commit()
    return (await _brand_of(agent.id, session))[0]


@router.put(
    "/me/brand/logo",
    response_model=BrandResponse,
    summary="Set my logo",
    dependencies=[Depends(refuse_a_viewer), Depends(per_ip_route_limit(20, "brand-logo"))],
)
async def set_logo(
    file: UploadFile = File(..., description="JPEG, PNG or WebP, at most 5 MB"),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> BrandResponse:
    """The logo is kept as a small JPEG on white, with nothing else that was in the file."""
    data = await file.read(LOGO_BYTES + 1)
    if len(data) > LOGO_BYTES:
        raise _refusal("photo_too_large", "The logo is too large", 413)
    try:
        picture = await take_in(data)
    except PhotoError as exc:
        raise _refusal(exc.reason, "Send a JPEG, a PNG or a WebP") from exc
    (await _brand_to_change(agent, session)).logo = picture.small
    await session.commit()
    return (await _brand_of(agent.id, session))[0]


@router.delete(
    "/me/brand/logo",
    response_model=BrandResponse,
    summary="Take my logo away",
    dependencies=[Depends(refuse_a_viewer)],
)
async def remove_logo(
    agent: User = Depends(get_current_agent), session: AsyncSession = Depends(get_db)
) -> BrandResponse:
    (await _brand_to_change(agent, session)).logo = None
    await session.commit()
    return (await _brand_of(agent.id, session))[0]


# On paper, and for whoever has the link


async def _paper(
    valuation: DeedValuation, language: ReportLanguage, session: AsyncSession
) -> Response:
    brand, logo = await _brand_of(valuation.user_id, session)
    file = await asyncio.to_thread(valuation_pdf, figures_of(valuation), brand, logo, language)
    where = "-".join(
        "".join(ch if ch.isalnum() and ch.isascii() else " " for ch in fold(part)).strip()
        for part in (valuation.city, valuation.street)
        if part
    ).replace(" ", "-")
    name = f"{'analiza-cen' if language == 'pl' else 'price-analysis'}-{where}-{valuation.valued_on}.pdf"
    return Response(
        file,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
        },
    )


_PDF: dict[int | str, dict[str, Any]] = {200: {"content": {"application/pdf": {}}}}


@router.get(
    "/me/valuations/{valuation_id}/pdf",
    summary="The report as a PDF",
    response_class=Response,
    responses=_PDF,
    dependencies=[Depends(per_ip_route_limit(30, "valuation-pdf"))],
)
async def download_valuation(
    valuation_id: str,
    language: ReportLanguage = Query("pl"),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> Response:
    return await _paper(await _own(valuation_id, agent, session), language, session)


async def _shared(token: str, session: AsyncSession) -> DeedValuation:
    found: Optional[DeedValuation] = await session.scalar(
        select(DeedValuation).where(DeedValuation.share_token == token)
    )
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This link does not open a valuation")
    return found


@router.get("/valuations/shared/{token}", response_model=SharedValuationResponse)
async def get_shared_valuation(
    token: str, response: Response, session: AsyncSession = Depends(get_db)
) -> SharedValuationResponse:
    """The report behind a link: every deed, every reason, and who made it."""
    valuation = await _shared(token, session)
    brand, _ = await _brand_of(valuation.user_id, session)
    response.headers["Cache-Control"] = "no-store"
    return SharedValuationResponse(**figures_of(valuation).model_dump(), brand=brand)


@router.get(
    "/valuations/shared/{token}/pdf",
    response_class=Response,
    responses=_PDF,
    dependencies=[Depends(per_ip_route_limit(30, "valuation-pdf"))],
)
async def download_shared_valuation(
    token: str,
    language: ReportLanguage = Query("pl"),
    session: AsyncSession = Depends(get_db),
) -> Response:
    return await _paper(await _shared(token, session), language, session)
