"""The properties of an agent: a sheet, a form, a correction, a list.

They stay with the agent. Nothing here writes to the catalogue, so neither the
search nor the assistant answers with them.
"""

import asyncio
import io
import re
import secrets
import zipfile
from collections.abc import AsyncIterator
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_agent, refuse_a_viewer
from api.middleware.rate_limit import per_ip_route_limit
from core.text import fold
from data.agent_sheet import (
    MAX_BYTES,
    MAX_ROWS,
    RowError,
    Sheet,
    SheetError,
    SheetRow,
    number_key,
    read_sheet,
)
from data.agent_sheet_export import write_sheet
from data.schemas import PropertyType
from db.database import get_db
from db.models import AgentProperty, User
from db.photo_repos import PhotoRepository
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
    return number_key(reference) or secrets.token_hex(32)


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


@dataclass
class _Plan:
    """What the rows of a sheet are to the listings that are here."""

    new: list[SheetRow] = field(default_factory=list)
    known: int = 0
    # The known ones the sheet says something else about, and what it says.
    news: list[tuple[AgentProperty, dict[str, Any]]] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)


async def _plan(sheet: Sheet, repo: AgentPropertyRepository) -> _Plan:
    """A row is the listing it was when it went out, or the one with its number."""
    by_key = await repo.known([row.source_key for row in sheet.rows])
    by_id = {row.id: row for row in await repo.by_ids([r.record for r in sheet.rows if r.record])}
    plan = _Plan(errors=list(sheet.errors))
    taken = {row.source_key for row in (*by_key.values(), *by_id.values())}
    met: set[str] = set()
    for row in sheet.rows:
        before = by_id.get(row.record or "")
        if before is None or before.id in met:
            before = by_key.get(row.source_key)
        if before is None or before.id in met:
            if row.source_key in taken:
                plan.errors.append(RowError(row.row, "reference", "repeated"))
                continue
            taken.add(row.source_key)
            plan.new.append(row)
            continue
        met.add(before.id)
        plan.known += 1
        now = read_facts(before)
        news = {name: value for name, value in row.stated.items() if now.get(name) != value}
        if "reference" in news and row.source_key != before.source_key:
            if row.source_key in taken:
                plan.errors.append(RowError(row.row, "reference", "taken"))
                continue
            taken.add(row.source_key)
            news["source_key"] = row.source_key
        if news:
            plan.news.append((before, news))
    return plan


@router.post(
    "/import/preview",
    response_model=SheetPreviewResponse,
    summary="See what a sheet would bring",
    dependencies=[Depends(refuse_a_viewer), Depends(per_ip_route_limit(60, "sheet-preview"))],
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
    plan = await _plan(sheet, AgentPropertyRepository(session, agent.id))
    return SheetPreviewResponse(
        columns=[SheetColumnResponse(**asdict(column)) for column in sheet.columns],
        rows=len(plan.new) + plan.known,
        new=len(plan.new),
        known=plan.known,
        changed=len(plan.news),
        errors=_named(plan.errors),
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
    plan = await _plan(sheet, repo)
    if plan.new and await repo.count() + len(plan.new) > MAX_PROPERTIES:
        raise _refusal("account_full")
    changed = plan.news if update else []
    for before, news in changed:
        write_facts(before, news)
    try:
        added = await repo.add([(row.source_key, row.facts) for row in plan.new])
        await session.commit()
    except IntegrityError as exc:
        # The same sheet, sent twice at once: the other request brought the rows.
        raise HTTPException(status.HTTP_409_CONFLICT, "This sheet is being imported") from exc
    return SheetImportResponse(
        imported=len(plan.new),
        updated=len(changed),
        already_there=plan.known - len(changed),
        errors=_named(plan.errors),
        unclear=_named(sheet.unclear),
        ignored_columns=sheet.ignored_columns,
        records={
            row.record: here.id for row, here in zip(plan.new, added, strict=True) if row.record
        },
    )


_KINDS = {
    "zip": "application/zip",
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class _Outbox(io.RawIOBase):
    """Where an archive is written to while it is being sent."""

    def __init__(self) -> None:
        self.waiting: list[bytes] = []

    def writable(self) -> bool:
        return True

    def write(self, data: Any) -> int:
        self.waiting.append(bytes(data))
        return len(data)

    def take(self) -> bytes:
        ready, self.waiting = b"".join(self.waiting), []
        return ready


async def _archive(
    sheet: bytes, rows: list[AgentProperty], photos: PhotoRepository
) -> AsyncIterator[bytes]:
    """The workbook and the photos, one in the memory at a time."""
    outbox = _Outbox()
    # A JPEG does not get smaller.
    with zipfile.ZipFile(outbox, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("listings.xlsx", sheet)
        for row in rows:
            number = re.sub(r"[^a-z0-9]+", "-", fold(row.reference or "")).strip("-")
            # The id is the record key of the sheet: the import finds the way back by it.
            folder = "-".join(filter(None, (number[:40], row.id)))
            for position, photo in enumerate(row.photos, start=1):
                picture = await photos.picture(photo.id, "large")
                plan = "-plan" if photo.kind == "plan" else ""
                if picture:
                    archive.writestr(f"photos/{folder}/{position:02}{plan}.jpg", picture)
                yield outbox.take()
    yield outbox.take()


@router.get(
    "/export",
    summary="Take my properties out",
    response_class=Response,
    responses={200: {"content": {kind: {} for kind in _KINDS.values()}}},
    dependencies=[Depends(per_ip_route_limit(10, "sheet-export"))],
)
async def export_own_properties(
    form: Literal["xlsx", "csv", "zip"] = Query(
        "xlsx", alias="format", description="`zip` is the workbook with the photos"
    ),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Every listing with every fact. The import reads the file back without a loss."""
    rows = await AgentPropertyRepository(session, agent.id).everything()
    sheet = "csv" if form == "csv" else "xlsx"
    file = await asyncio.to_thread(write_sheet, [read_facts(row) for row in rows], sheet)
    name = f"listings-{datetime.now(UTC).date().isoformat()}.{form}"
    if form == "zip":
        archive = _archive(file, rows, PhotoRepository(session))
        return StreamingResponse(
            archive,
            media_type=_KINDS[form],
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )
    return Response(
        file,
        media_type=_KINDS[form],
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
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
