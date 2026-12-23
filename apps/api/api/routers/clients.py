"""The clients of an agent, and what waits for them today.

A client stays with the agent they came to: no colleague reads the card, and the
owner of the agency does not either. No open client is without a next step and a
day for it - a new message gives them today, and an answer has to name the next one.
"""

from datetime import UTC, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_agent, refuse_a_viewer
from db.client_repos import OPEN, UNANSWERED, ClientRepository
from db.database import get_db
from db.models import Client, User
from db.schemas.agency import ColleaguePropertyResponse
from db.schemas.clients import (
    CalendarDay,
    ClientAnswer,
    ClientCreate,
    ClientEnquiry,
    ClientListResponse,
    ClientMatch,
    ClientMatchesResponse,
    ClientNoteCreate,
    ClientNoteResponse,
    ClientResponse,
    ClientStatus,
    ClientSummary,
    ClientUpdate,
    ClientViewing,
    ClientWants,
    MatchMiss,
    NextStep,
    TodayResponse,
)
from db.workspace_repos import AgentPropertyRepository, read_facts
from services.matching import BEND, Verdict, ranked
from services.today import LIKED, day_in_utc, shortlist_summary, todays_list

router = APIRouter(prefix="/me", tags=["Agent workspace"])

MAX_CLIENTS = 5000


def _missing(what: str = "Client") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")


async def _card(client_id: str, clients: ClientRepository) -> Client:
    client = await clients.get(client_id)
    if client is None:
        raise _missing()
    return client


def _response(client: Client) -> ClientResponse:
    shown = ClientSummary.model_validate(client).model_dump()
    return ClientResponse(
        **shown,
        wants=ClientWants.model_validate(client.wants) if client.wants else None,
        shortlists=[shortlist_summary(shortlist) for shortlist in client.shortlists],
        notes=[ClientNoteResponse.model_validate(note) for note in client.notes],
        enquiries=[ClientEnquiry.model_validate(enquiry) for enquiry in client.enquiries],
        viewings=[ClientViewing.model_validate(viewing) for viewing in client.viewings],
    )


def _plan(client: Client, step: NextStep) -> None:
    client.status, client.next_step, client.next_on = step.status, step.next_step, step.next_on
    client.planned_at = datetime.now(UTC)


@router.get("/today", response_model=TodayResponse, summary="What waits for me today")
async def get_today(
    day: CalendarDay = Query(..., description="The day it is where the agent is"),
    utc_offset: int = Query(
        0, ge=-840, le=840, description="Minutes the clock of the agent is ahead of UTC"
    ),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> TodayResponse:
    """Everybody who waits for an answer, is seen today, or has a step that is due.

    Each of them once, with every reason. Who waits comes first, the longest first.
    """
    clients = ClientRepository(session, agent.id)
    start, end = day_in_utc(day, utc_offset)
    return TodayResponse(
        day=day,
        items=todays_list(list(await clients.waiting(day, start, end)), day, start, end),
        open_clients=await clients.count(Client.status == OPEN),
        next_on=await clients.next_day_after(day),
    )


@router.get("/clients", response_model=ClientListResponse, summary="Search my clients")
async def list_clients(
    q: str = Query("", max_length=200, description="A name, an address or a number"),
    client_status: Optional[ClientStatus] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientListResponse:
    """The next step first. The ones that ended come last."""
    rows, total = await ClientRepository(session, agent.id).find(q, client_status, limit, offset)
    return ClientListResponse(
        items=[ClientSummary.model_validate(row) for row in rows], total=total
    )


@router.post(
    "/clients",
    response_model=ClientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a client",
    dependencies=[Depends(refuse_a_viewer)],
)
async def create_client(
    body: ClientCreate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientResponse:
    clients = ClientRepository(session, agent.id)
    if await clients.count() >= MAX_CLIENTS:
        raise HTTPException(422, {"code": "account_full", "message": "No room for more clients"})
    client = Client(name=body.name, email=body.email, phone=body.phone)
    _plan(client, body)
    await clients.add(client)
    if body.note:
        await clients.note(client.id, body.note)
    await session.commit()
    return _response(await _card(client.id, clients))


@router.get("/clients/{client_id}", response_model=ClientResponse, summary="Get a client")
async def get_client(
    client_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientResponse:
    return _response(await _card(client_id, ClientRepository(session, agent.id)))


@router.patch(
    "/clients/{client_id}",
    response_model=ClientResponse,
    summary="Correct a client",
    dependencies=[Depends(refuse_a_viewer)],
)
async def update_client(
    client_id: str,
    body: ClientUpdate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientResponse:
    clients = ClientRepository(session, agent.id)
    client = await _card(client_id, clients)
    for name, value in body.model_dump(exclude_unset=True).items():
        setattr(client, name, value)
    await session.commit()
    return _response(await _card(client_id, clients))


@router.put(
    "/clients/{client_id}/next-step",
    response_model=ClientResponse,
    summary="Say what happens next",
    dependencies=[Depends(refuse_a_viewer)],
)
async def plan_next_step(
    client_id: str,
    body: NextStep,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientResponse:
    """What and on which day, or how it ended. Open without a day is refused."""
    clients = ClientRepository(session, agent.id)
    _plan(await _card(client_id, clients), body)
    await session.commit()
    return _response(await _card(client_id, clients))


@router.put(
    "/clients/{client_id}/wants",
    response_model=ClientResponse,
    summary="Say what a client looks for",
    dependencies=[Depends(refuse_a_viewer)],
)
async def set_wants(
    client_id: str,
    body: ClientWants,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientResponse:
    clients = ClientRepository(session, agent.id)
    (await _card(client_id, clients)).wants = body.model_dump(mode="json")
    await session.commit()
    return _response(await _card(client_id, clients))


SHOWN, SHOWN_NEAR = 50, 20


@router.get(
    "/clients/{client_id}/matches",
    response_model=ClientMatchesResponse,
    summary="Find what fits a client",
)
async def match_client(
    client_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientMatchesResponse:
    """The agent's own properties and those of colleagues, against what the client looks for.

    A match keeps every limit. A near one misses a single limit by a little, or does not
    say whether it keeps one; each says which. Nothing is asked of a model.
    """
    client = await _card(client_id, ClientRepository(session, agent.id))
    if not client.wants:
        return ClientMatchesResponse(matches=[], near=[], matches_total=0, near_total=0)
    wants = ClientWants.model_validate(client.wants)
    highest = None if wants.max_price is None else wants.max_price * (1 + BEND)
    offered = await AgentPropertyRepository(session, agent.id).offered(
        wants.listing_type.value, highest, wants.currency
    )
    facts = {row.id: {**read_facts(row), "agent_name": name} for row, name in offered}
    items = [item for shortlist in client.shortlists for item in shortlist.items]
    sent = {item.property_id for item in items}
    liked = {item.property_id for item in items if item.reaction == LIKED}

    def shown(key: str, verdict: Verdict) -> ClientMatch:
        return ClientMatch(
            property=ColleaguePropertyResponse.model_validate(facts[key]),
            fits=verdict.fits,
            wishes=verdict.wishes,
            misses=[MatchMiss.model_validate(miss) for miss in verdict.misses],
            sent=key in sent,
            liked=key in liked,
        )

    found = ranked(wants, facts.items())
    matches = [one for one in found if one[1].is_match]
    near = found[len(matches) :]
    return ClientMatchesResponse(
        matches=[shown(*one) for one in matches[:SHOWN]],
        near=[shown(*one) for one in near[:SHOWN_NEAR]],
        matches_total=len(matches),
        near_total=len(near),
    )


@router.post(
    "/clients/{client_id}/answered",
    response_model=ClientResponse,
    summary="The messages of a client are answered",
    dependencies=[Depends(refuse_a_viewer)],
)
async def answer_client(
    client_id: str,
    body: ClientAnswer,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientResponse:
    """Take the messages off the list and say what happens next, in one request.

    The agent sends the letter from their own mail. Nothing is sent from here.
    """
    clients = ClientRepository(session, agent.id)
    client = await _card(client_id, clients)
    now = datetime.now(UTC)
    for enquiry in client.enquiries:
        if enquiry.status in UNANSWERED:
            enquiry.status, enquiry.responded_at = "responded", now
    if body.text:
        await clients.note(client_id, body.text, kind="answer")
    _plan(client, body)
    await session.commit()
    return _response(await _card(client_id, clients))


@router.delete(
    "/clients/{client_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a client",
    dependencies=[Depends(refuse_a_viewer)],
)
async def delete_client(
    client_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> None:
    """The card, the notes, and every message and viewing they asked for."""
    if not await ClientRepository(session, agent.id).delete(client_id):
        raise _missing()
    await session.commit()


@router.post(
    "/clients/{client_id}/notes",
    response_model=ClientNoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Write a note",
    dependencies=[Depends(refuse_a_viewer)],
)
async def add_note(
    client_id: str,
    body: ClientNoteCreate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ClientNoteResponse:
    clients = ClientRepository(session, agent.id)
    await _card(client_id, clients)
    note = await clients.note(client_id, body.text)
    await session.commit()
    return ClientNoteResponse.model_validate(note)


@router.delete(
    "/clients/{client_id}/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a note",
    dependencies=[Depends(refuse_a_viewer)],
)
async def delete_note(
    client_id: str,
    note_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> None:
    if not await ClientRepository(session, agent.id).delete_note(client_id, note_id):
        raise _missing("Note")
    await session.commit()
