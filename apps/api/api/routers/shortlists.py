"""Shortlists: an agent picks properties for a client, and the client answers.

The client has no account. The link is the whole permission: whoever has it reads
the list and marks what they like, until the agent takes it back. The link works
the way the link of a market analysis does (`cma.py`).
"""

import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import get_current_agent, refuse_a_viewer
from api.middleware.rate_limit import per_ip_route_limit
from api.routers.own_properties import property_response
from data.shown_place import shown_place
from db.client_repos import ClientRepository
from db.database import get_db
from db.models import Shortlist, ShortlistItem, User
from db.photo_repos import PhotoRepository
from db.schemas.workspace import (
    PhotoSize,
    Reaction,
    SharedShortlistItem,
    SharedShortlistResponse,
    ShortlistCreate,
    ShortlistItemResponse,
    ShortlistListResponse,
    ShortlistResponse,
    ShortlistShareResponse,
    ShortlistSummary,
)
from db.workspace_repos import AgentPropertyRepository, ShortlistRepository, read_facts

router = APIRouter(prefix="/shortlists", tags=["Agent workspace"])

LIKED = "liked"


def _missing(what: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, what)


def _response(shortlist: Shortlist) -> ShortlistResponse:
    return ShortlistResponse(
        id=shortlist.id,
        name=shortlist.name,
        client_id=shortlist.client_id,
        share_token=shortlist.share_token,
        items=[
            ShortlistItemResponse(
                id=item.id,
                liked=item.reaction == LIKED,
                reacted_at=item.reacted_at,
                property=property_response(item.property),
            )
            for item in shortlist.items
        ],
        created_at=shortlist.created_at,
    )


def _public(item: ShortlistItem) -> SharedShortlistItem:
    """The schema is the list of what may leave: everything else is dropped here."""
    facts = read_facts(item.property)
    return SharedShortlistItem.model_validate(
        {**facts, **shown_place(facts), "id": item.id, "liked": item.reaction == LIKED}
    )


async def _own(shortlist_id: str, agent: User, session: AsyncSession) -> Shortlist:
    """The agent's shortlist. Anybody else's does not exist for them."""
    shortlist = await ShortlistRepository(session).own(shortlist_id, agent.id)
    if shortlist is None:
        raise _missing("Shortlist not found")
    return shortlist


@router.post(
    "",
    response_model=ShortlistResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a shortlist",
    dependencies=[Depends(refuse_a_viewer)],
)
async def create_shortlist(
    body: ShortlistCreate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ShortlistResponse:
    if body.client_id and not await ClientRepository(session, agent.id).get(body.client_id):
        raise _missing("Client not found")
    rows = await AgentPropertyRepository(session, agent.id).readable(body.property_ids)
    if len(rows) != len(set(body.property_ids)):
        raise _missing("Property not found")
    created = await ShortlistRepository(session).create(agent.id, body.name, rows, body.client_id)
    await session.commit()
    return _response(await _own(created.id, agent, session))


@router.get("", response_model=ShortlistListResponse, summary="List my shortlists")
async def list_shortlists(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ShortlistListResponse:
    rows, total = await ShortlistRepository(session).summaries(agent.id, limit, offset)
    return ShortlistListResponse(
        items=[
            ShortlistSummary(
                id=shortlist.id,
                name=shortlist.name,
                shared=shortlist.share_token is not None,
                property_count=properties,
                liked_count=liked,
                created_at=shortlist.created_at,
            )
            for shortlist, properties, liked in rows
        ],
        total=total,
    )


@router.get("/{shortlist_id}", response_model=ShortlistResponse, summary="Get a shortlist")
async def get_shortlist(
    shortlist_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ShortlistResponse:
    return _response(await _own(shortlist_id, agent, session))


@router.post(
    "/{shortlist_id}/share",
    response_model=ShortlistShareResponse,
    dependencies=[Depends(refuse_a_viewer)],
)
async def share_shortlist(
    shortlist_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ShortlistShareResponse:
    """Give the shortlist a link that opens without an account.

    A shortlist has one link: asking again returns the same one.
    """
    shortlist = await _own(shortlist_id, agent, session)
    if not shortlist.share_token:
        shortlist.share_token = secrets.token_urlsafe(32)
        await session.commit()
    return ShortlistShareResponse(share_token=shortlist.share_token)


@router.delete(
    "/{shortlist_id}/share",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(refuse_a_viewer)],
)
async def stop_sharing_shortlist(
    shortlist_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Take the link back. It stops working at once, and the next one is new."""
    shortlist = await _own(shortlist_id, agent, session)
    shortlist.share_token = None
    await session.commit()


@router.get("/shared/{token}", response_model=SharedShortlistResponse)
async def get_shared_shortlist(
    token: str,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> SharedShortlistResponse:
    """The shortlist behind a link. It needs no account and does not name the agent."""
    shortlist = await ShortlistRepository(session).shared(token)
    if shortlist is None:
        raise _missing("This link does not open a shortlist")
    response.headers["Cache-Control"] = "no-store"
    return SharedShortlistResponse(items=[_public(item) for item in shortlist.items])


@router.get(
    "/shared/{token}/photos/{photo_id}",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}}},
)
async def get_shared_photo(
    token: str,
    photo_id: str,
    size: PhotoSize = Query("small"),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """A photo of a property of this shortlist, while the link works."""
    picture = await PhotoRepository(session).behind_a_link(token, photo_id, size)
    if picture is None:
        raise _missing("This link does not open a shortlist")
    return Response(picture, media_type="image/jpeg")


@router.put(
    "/shared/{token}/items/{item_id}",
    response_model=SharedShortlistItem,
    dependencies=[Depends(per_ip_route_limit(30, "shortlist-reaction"))],
)
async def react_to_shared_property(
    token: str,
    item_id: str,
    body: Reaction,
    session: AsyncSession = Depends(get_db),
) -> SharedShortlistItem:
    """Say whether the client likes the property. Saying it twice changes nothing."""
    item = await ShortlistRepository(session).shared_item(token, item_id)
    if item is None:
        raise _missing("This link does not open a shortlist")
    if body.liked != (item.reaction == LIKED):
        item.reaction = LIKED if body.liked else None
        item.reacted_at = datetime.now(UTC) if body.liked else None
        await session.commit()
    return _public(item)
