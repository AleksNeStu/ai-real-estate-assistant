"""The properties of an agent: a sheet, a form, a correction, a list.

They stay with the agent. Nothing here writes to the catalogue, so neither the
search nor the assistant answers with them.
"""

import asyncio
import secrets
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_agent, refuse_a_viewer
from api.middleware.rate_limit import per_ip_route_limit
from data.agent_sheet import MAX_BYTES, RowError, SheetError, read_sheet, source_key
from db.database import get_db
from db.models import AgentProperty, User
from db.schemas.workspace import (
    AgentPropertyCreate,
    AgentPropertyListResponse,
    AgentPropertyResponse,
    AgentPropertyUpdate,
    CurrencyType,
    SheetImportResponse,
    SheetRowError,
)
from db.workspace_repos import AgentPropertyRepository, read_facts, write_facts

router = APIRouter(prefix="/me/properties", tags=["Agent workspace"])

MAX_PROPERTIES = 2000

_REFUSALS = {
    "format": "Send a CSV or an XLSX file",
    "too_large": "The file is too large",
    "too_many_rows": "The sheet has too many rows",
    "empty": "The sheet has no listings",
    "no_city_column": "The sheet has no column with the city",
    "unreadable": "The file cannot be read",
    "account_full": "The account has no room for so many listings",
    "reference_taken": "Another of your listings has this number",
}


def _refusal(code: str, http_status: int = 422) -> HTTPException:
    return HTTPException(http_status, {"code": code, "message": _REFUSALS[code]})


def _missing() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Property not found")


def _named(cells: list[RowError]) -> list[SheetRowError]:
    return [SheetRowError(row=c.row, field=c.field, reason=c.reason) for c in cells]


def property_response(row: AgentProperty) -> AgentPropertyResponse:
    return AgentPropertyResponse.model_validate(read_facts(row))


@router.get("", response_model=AgentPropertyListResponse, summary="List my properties")
async def list_own_properties(
    q: Optional[str] = Query(None, max_length=100, description="Words of the title or the place"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=MAX_PROPERTIES),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> AgentPropertyListResponse:
    rows, total = await AgentPropertyRepository(session, agent.id).page(
        (q or "").strip() or None, limit, offset
    )
    return AgentPropertyListResponse(items=[property_response(row) for row in rows], total=total)


def _key_of(reference: Optional[str]) -> str:
    """What the listing goes by when a sheet comes. Without a number, no row is this one."""
    return source_key({"reference": reference}) if reference else secrets.token_hex(32)


@router.post(
    "",
    response_model=AgentPropertyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a property",
    dependencies=[Depends(refuse_a_viewer)],
)
async def create_own_property(
    body: AgentPropertyCreate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> AgentPropertyResponse:
    repo = AgentPropertyRepository(session, agent.id)
    key = _key_of(body.reference)
    if await repo.has_another(key):
        raise _refusal("reference_taken", status.HTTP_409_CONFLICT)
    if await repo.count() >= MAX_PROPERTIES:
        raise _refusal("account_full")
    try:
        [row] = await repo.add([(key, body.model_dump(exclude_none=True, mode="json"))])
        await session.commit()
    except IntegrityError as exc:
        raise _refusal("reference_taken", status.HTTP_409_CONFLICT) from exc
    return property_response(row)


@router.post(
    "/import",
    response_model=SheetImportResponse,
    summary="Import my properties from a sheet",
    dependencies=[Depends(refuse_a_viewer), Depends(per_ip_route_limit(10, "sheet-import"))],
)
async def import_own_properties(
    file: UploadFile = File(..., description="CSV or XLSX, at most 500 rows and 5 MB"),
    listing_type: Literal["sale", "rent"] = Form(
        ..., description="What the rows are when they do not say it"
    ),
    currency: CurrencyType = Form("PLN", description="The currency of a price without one"),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> SheetImportResponse:
    """Add the rows that can be read, and name every one that cannot.

    A row that came in before is left as it is now, corrections included.
    """
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise _refusal("too_large", status.HTTP_413_CONTENT_TOO_LARGE)
    try:
        sheet = await asyncio.to_thread(
            read_sheet, file.filename or "", data, listing_type, currency
        )
    except SheetError as exc:
        raise _refusal(exc.reason) from exc

    repo = AgentPropertyRepository(session, agent.id)
    rows = {row.source_key: row.facts for row in sheet.rows}
    known = await repo.known(list(rows))
    new = [(key, facts) for key, facts in rows.items() if key not in known]
    if new and await repo.count() + len(new) > MAX_PROPERTIES:
        raise _refusal("account_full")
    try:
        await repo.add(new)
        await session.commit()
    except IntegrityError as exc:
        # The same sheet, sent twice at once: the other request brought the rows.
        raise HTTPException(status.HTTP_409_CONFLICT, "This sheet is being imported") from exc
    return SheetImportResponse(
        imported=len(new),
        already_there=len(sheet.rows) - len(new),
        errors=_named(sheet.errors),
        unclear=_named(sheet.unclear),
        ignored_columns=sheet.ignored_columns,
    )


@router.patch(
    "/{property_id}",
    response_model=AgentPropertyResponse,
    summary="Correct a property",
    dependencies=[Depends(refuse_a_viewer)],
)
async def update_own_property(
    property_id: str,
    body: AgentPropertyUpdate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> AgentPropertyResponse:
    repo = AgentPropertyRepository(session, agent.id)
    row = next(iter(await repo.by_ids([property_id])), None)
    if row is None:
        raise _missing()
    change = body.model_dump(exclude_unset=True, mode="json")
    if "reference" in change and change["reference"] != row.reference:
        change["source_key"] = _key_of(change["reference"])
        if await repo.has_another(change["source_key"], than=row.id):
            raise _refusal("reference_taken", status.HTTP_409_CONFLICT)
    write_facts(row, change)
    try:
        await session.commit()
    except IntegrityError as exc:
        raise _refusal("reference_taken", status.HTTP_409_CONFLICT) from exc
    return property_response(row)


@router.delete(
    "/{property_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a property",
    dependencies=[Depends(refuse_a_viewer)],
)
async def delete_own_property(
    property_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> None:
    """It leaves the shortlists it was in as well, and every search at once."""
    if not await AgentPropertyRepository(session, agent.id).delete(property_id):
        raise _missing()
    await session.commit()
