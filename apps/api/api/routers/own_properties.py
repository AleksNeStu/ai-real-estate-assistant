"""The properties of an agent: a sheet, a form, a correction, a list.

They stay with the agent. Nothing here writes to the catalogue, so neither the
search nor the assistant answers with them.
"""

import asyncio
import secrets
from dataclasses import asdict, dataclass
from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_agent, refuse_a_viewer
from api.middleware.rate_limit import per_ip_route_limit
from data.agent_sheet import (
    MAX_BYTES,
    MAX_ROWS,
    RowError,
    Sheet,
    SheetError,
    SheetRow,
    read_sheet,
    source_key,
)
from data.schemas import PropertyType
from db.database import get_db
from db.models import AgentProperty, User
from db.schemas.workspace import (
    MAX_PROPERTIES,
    AgentPropertyCreate,
    AgentPropertyListResponse,
    AgentPropertyResponse,
    AgentPropertyUpdate,
    CurrencyType,
    ListingQuery,
    SheetColumnResponse,
    SheetImportResponse,
    SheetPreviewResponse,
    SheetRowError,
)
from db.workspace_repos import AgentPropertyRepository, read_facts, write_facts

router = APIRouter(prefix="/me/properties", tags=["Agent workspace"])

_REFUSALS = {
    "format": "Send a CSV or an XLSX file",
    "too_large": "The file is too large",
    "too_many_rows": "The sheet has too many rows",
    "empty": "The sheet has no listings",
    "no_city_column": "The sheet has no column with the city",
    "unreadable": "The file cannot be read",
    "mapping": "The columns are not told in a way that can be read",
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


@router.get("", response_model=AgentPropertyListResponse, summary="Search my properties")
async def list_own_properties(
    query: Annotated[ListingQuery, Query()],
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> AgentPropertyListResponse:
    found = await AgentPropertyRepository(session, agent.id).find(query)
    return AgentPropertyListResponse(
        items=[property_response(row) for row, _ in found.rows],
        total=found.total,
        cities=found.cities,
    )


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


_MAPPING = TypeAdapter(dict[int, Optional[str]])


@dataclass(frozen=True)
class SentSheet:
    """A file with listings, and what the agent answers for it."""

    name: str
    data: bytes
    listing_type: str
    property_type: Optional[str]
    currency: str
    mapping: Optional[str]

    async def read(self, *, preview: bool = False) -> Sheet:
        try:
            mapping = _MAPPING.validate_json(self.mapping) if self.mapping else None
        except ValidationError as exc:
            raise _refusal("mapping") from exc
        try:
            return await asyncio.to_thread(
                read_sheet,
                self.name,
                self.data,
                self.listing_type,
                self.currency,
                property_type=self.property_type,
                mapping=mapping,
                preview=preview,
            )
        except SheetError as exc:
            raise _refusal(exc.reason) from exc


async def sent_sheet(
    file: UploadFile = File(
        ..., description=f"CSV or XLSX, at most {MAX_ROWS} rows and {MAX_BYTES // 1024**2} MB"
    ),
    listing_type: Literal["sale", "rent"] = Form(
        ..., description="What the rows are when they do not say it"
    ),
    property_type: Optional[PropertyType] = Form(
        None, description="What they are otherwise. Nothing said: `other`"
    ),
    currency: CurrencyType = Form("PLN", description="The currency of a price without one"),
    mapping: Optional[str] = Form(
        None,
        max_length=10_000,
        description="JSON: the number of a column, from 0, to the fact it holds, or to null."
        " A column that is not named here is read by its header",
    ),
) -> SentSheet:
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise _refusal("too_large", status.HTTP_413_CONTENT_TOO_LARGE)
    kind = property_type.value if property_type else None
    return SentSheet(file.filename or "", data, listing_type, kind, currency, mapping)


def _news(row: AgentProperty, sheet_row: SheetRow) -> dict[str, Any]:
    """What the sheet says else about a property that is here. Silence says nothing."""
    now = read_facts(row)
    return {name: value for name, value in sheet_row.stated.items() if now.get(name) != value}


@router.post(
    "/import/preview",
    response_model=SheetPreviewResponse,
    summary="See what a sheet would bring",
    dependencies=[Depends(refuse_a_viewer), Depends(per_ip_route_limit(30, "sheet-preview"))],
)
async def preview_own_properties(
    sent: SentSheet = Depends(sent_sheet),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> SheetPreviewResponse:
    """The columns with the facts they are read as, and every row that would not come in.

    Nothing is written. The import is sent the file again, with the same answers.
    """
    sheet = await sent.read(preview=True)
    known = await AgentPropertyRepository(session, agent.id).known(
        [row.source_key for row in sheet.rows]
    )
    changed = [r for r in sheet.rows if r.source_key in known and _news(known[r.source_key], r)]
    return SheetPreviewResponse(
        columns=[SheetColumnResponse(**asdict(column)) for column in sheet.columns],
        rows=len(sheet.rows),
        new=len(sheet.rows) - len(known),
        known=len(known),
        changed=len(changed),
        errors=_named(sheet.errors),
        unclear=_named(sheet.unclear),
    )


@router.post(
    "/import",
    response_model=SheetImportResponse,
    summary="Import my properties from a sheet",
    dependencies=[Depends(refuse_a_viewer), Depends(per_ip_route_limit(10, "sheet-import"))],
)
async def import_own_properties(
    sent: SentSheet = Depends(sent_sheet),
    update: bool = Form(
        False, description="Also change the listings that are here to what the sheet says now"
    ),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> SheetImportResponse:
    """Add the rows that can be read, and name every one that cannot.

    A row that came in before is left as it is now, corrections included, unless
    the agent asks for the update. An empty cell takes nothing back.
    """
    sheet = await sent.read()
    repo = AgentPropertyRepository(session, agent.id)
    known = await repo.known([row.source_key for row in sheet.rows])
    new = [(row.source_key, row.facts) for row in sheet.rows if row.source_key not in known]
    if new and await repo.count() + len(new) > MAX_PROPERTIES:
        raise _refusal("account_full")
    updated = 0
    for row in sheet.rows if update else []:
        before = known.get(row.source_key)
        if before is not None and (news := _news(before, row)):
            write_facts(before, news)
            updated += 1
    try:
        await repo.add(new)
        await session.commit()
    except IntegrityError as exc:
        # The same sheet, sent twice at once: the other request brought the rows.
        raise HTTPException(status.HTTP_409_CONFLICT, "This sheet is being imported") from exc
    return SheetImportResponse(
        imported=len(new),
        updated=updated,
        already_there=len(known) - updated,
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
