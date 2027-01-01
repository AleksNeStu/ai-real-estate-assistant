"""The agency: agents who see each other's listings.

Anybody can sign up as an agent, so nobody is anybody's colleague until they are
asked in. Whoever runs the installation opens the agency, unless an extension
decides who does; its owners send links, one for each person. The members share
their listings and nothing else: a client, their messages and their papers stay
with the agent they came to.
"""

import secrets
from typing import Annotated, Any, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import extensions
from api.deps.auth import (
    get_current_active_user,
    get_current_agent,
    may_open_an_agency,
    start_as_agent,
)
from api.routers.listing_photos import photo_room
from db.agency_repos import OWNER, THE_AGENCY, VIEWER, AgencyRepository
from db.database import get_db
from db.models import AgencyInvitation, AgencyMember, User
from db.photo_repos import PhotoRepository
from db.row_rules import as_the_system
from db.schemas.agency import (
    AgencyCreate,
    AgencyInvitationCreate,
    AgencyInvitationLink,
    AgencyInvitationPreview,
    AgencyInvitationResponse,
    AgencyJoin,
    AgencyMemberResponse,
    AgencyMemberUpdate,
    AgencyResponse,
    AgencySummary,
    ColleaguePropertyListResponse,
    ColleaguePropertyResponse,
    HandOver,
    HandOverResponse,
)
from db.schemas.workspace import MAX_PROPERTIES, ListingQuery
from db.workspace_repos import AgentPropertyRepository, read_facts

router = APIRouter(prefix="/agency", tags=["Agent workspace"])

MAX_INVITATIONS = 20

_REFUSALS: dict[str, tuple[int, str]] = {
    "not_administrator": (403, "Whoever runs this installation opens the agency"),
    "may_not_open": (403, "You cannot open an agency here"),
    "may_not_join": (403, "You cannot join this agency now"),
    "owner_only": (403, "Only an owner of the agency can do this"),
    "no_agency": (404, "You are not in an agency"),
    "no_member": (404, "Nobody of this agency has this id"),
    "no_invitation": (404, "This link does not work any more"),
    "exists": (409, "This installation has its agency"),
    "already_member": (409, "You are in the agency already"),
    "last_owner": (409, "The agency needs an owner. Make somebody else one first"),
    "same_member": (409, "They have these listings already"),
    "viewer_receives_nothing": (409, "A viewer changes nothing. Make them an agent first"),
    "no_room": (409, "Their account has no room for so many listings or photos"),
    "too_many": (409, "Too many links are waiting. Take some back first"),
}


def _refusal(code: str) -> HTTPException:
    http_status, message = _REFUSALS[code]
    return HTTPException(http_status, {"code": code, "message": message})


def _person(member: AgencyMember, reader: AgencyMember) -> AgencyMemberResponse:
    return AgencyMemberResponse(
        id=member.id,
        name=member.user.full_name,
        email=member.user.email if reader.role == OWNER else None,
        role=member.role,
        me=member.id == reader.id,
    )


async def _mine(user: User, agencies: AgencyRepository) -> AgencyMember:
    member = await agencies.membership(user.id)
    if member is None:
        raise _refusal("no_agency")
    return member


async def _owned(user: User, agencies: AgencyRepository) -> AgencyMember:
    member = await _mine(user, agencies)
    if member.role != OWNER:
        raise _refusal("owner_only")
    return member


async def _refused_to_open(user: User, agencies: AgencyRepository) -> Optional[str]:
    """Why this person opens no agency, or nothing. An extension that decides it has the word."""
    if extensions.answers("may_open_agency"):
        # What an extension counts is not this person's: the agencies there are.
        async with as_the_system(agencies.session):
            agreed = await extensions.agree("may_open_agency", agencies.session, user)
        return None if agreed else "may_not_open"
    if not may_open_an_agency(user):
        return "not_administrator"
    return "exists" if await agencies.exists() else None


async def _seen_by(user: User, agencies: AgencyRepository) -> AgencyResponse:
    me = await agencies.membership(user.id)
    if me is None:
        may_open = await _refused_to_open(user, agencies) is None
        return AgencyResponse(may_open=may_open, members=[], invitations=[])
    waiting = await agencies.invitations(me.agency_id) if me.role == OWNER else []
    return AgencyResponse(
        agency=AgencySummary.model_validate(me.agency),
        my_role=me.role,
        may_open=False,
        members=[_person(member, me) for member in await agencies.members(me.agency_id)],
        invitations=[AgencyInvitationResponse.model_validate(link) for link in waiting],
    )


@router.get("", response_model=AgencyResponse, summary="My agency")
async def get_agency(
    agent: User = Depends(get_current_agent), session: AsyncSession = Depends(get_db)
) -> AgencyResponse:
    """The agency and its people. Somebody without one gets an empty answer, not an error."""
    return await _seen_by(agent, AgencyRepository(session))


@router.post(
    "",
    response_model=AgencyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Open the agency",
)
async def open_agency(
    body: AgencyCreate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> AgencyResponse:
    agencies = AgencyRepository(session)
    if await agencies.membership(agent.id):
        raise _refusal("already_member")
    several = extensions.answers("may_open_agency")
    if several:
        await agencies.lock_opening()
    refused = await _refused_to_open(agent, agencies)
    if refused:
        raise _refusal(refused)
    try:
        await agencies.open(body.name, agent.id, str(uuid4()) if several else THE_AGENCY)
        await session.commit()
    except IntegrityError as exc:
        # With an id of its own, what it met is the one agency a person can be in.
        raise _refusal("already_member" if several else "exists") from exc
    return await _seen_by(agent, agencies)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, summary="Close the agency")
async def close_agency(
    agent: User = Depends(get_current_agent), session: AsyncSession = Depends(get_db)
) -> None:
    """Everybody works on their own again, with everything that was theirs."""
    agencies = AgencyRepository(session)
    await agencies.close((await _owned(agent, agencies)).agency_id)
    await session.commit()
    extensions.tell(session)


@router.get(
    "/properties",
    response_model=ColleaguePropertyListResponse,
    summary="Search my colleagues' properties",
)
async def list_agency_properties(
    query: Annotated[ListingQuery, Query()],
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> ColleaguePropertyListResponse:
    agencies = AgencyRepository(session)
    found = await agencies.listings_of_colleagues(await _mine(agent, agencies), query)
    return ColleaguePropertyListResponse(
        items=[_colleague_property(read_facts(row), name) for row, name in found.rows],
        total=found.total,
        cities=found.cities,
    )


def _colleague_property(
    facts: dict[str, Any], agent_name: Optional[str]
) -> ColleaguePropertyResponse:
    return ColleaguePropertyResponse.model_validate({**facts, "agent_name": agent_name})


async def _somebody(
    member_id: str, user: User, agencies: AgencyRepository
) -> tuple[AgencyMember, AgencyMember]:
    """The one who asks and the one it is about, with nobody else changing the owners."""
    await agencies.lock((await _mine(user, agencies)).agency_id)
    me = await _mine(user, agencies)
    if member_id == me.id:
        return me, me
    if me.role != OWNER:
        raise _refusal("owner_only")
    member = await agencies.member(me.agency_id, member_id)
    if member is None:
        raise _refusal("no_member")
    return me, member


@router.patch(
    "/members/{member_id}", response_model=AgencyMemberResponse, summary="Change somebody's role"
)
async def change_role(
    member_id: str,
    body: AgencyMemberUpdate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> AgencyMemberResponse:
    agencies = AgencyRepository(session)
    me, member = await _somebody(member_id, agent, agencies)
    if me.role != OWNER:
        raise _refusal("owner_only")
    if body.role != OWNER and await agencies.is_last_owner(member):
        raise _refusal("last_owner")
    member.role = body.role
    await session.commit()
    return _person(member, me)


@router.post(
    "/members/{member_id}/hand-over",
    response_model=HandOverResponse,
    summary="Give somebody's listings to a colleague",
)
async def hand_listings_over(
    member_id: str,
    body: HandOver,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> HandOverResponse:
    """For somebody who leaves. Nobody corrects the listing of another, not even an owner."""
    agencies = AgencyRepository(session)
    me, giver = await _somebody(member_id, agent, agencies)
    if me.role != OWNER:
        raise _refusal("owner_only")
    receiver = await agencies.member(me.agency_id, body.to)
    if receiver is None:
        raise _refusal("no_member")
    if receiver.id == giver.id:
        raise _refusal("same_member")
    if receiver.role == VIEWER:
        raise _refusal("viewer_receives_nothing")
    moving, stayed = await agencies.to_hand_over(giver.user_id, receiver.user_id)
    listings = await AgentPropertyRepository(session, receiver.user_id).count() + len(moving)
    photos = await PhotoRepository(session).bytes_of(receiver.user_id)
    photos += sum(photo.size for row in moving for photo in row.photos)
    if moving and (listings > MAX_PROPERTIES or photos > photo_room()):
        raise _refusal("no_room")
    # The photos go along. A shortlist that was sent keeps showing what it showed.
    for row in moving:
        row.user_id = receiver.user_id
    await session.commit()
    return HandOverResponse(moved=len(moving), stayed=stayed)


@router.delete(
    "/members/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Leave the agency, or take somebody out of it",
)
async def remove_member(
    member_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> None:
    agencies = AgencyRepository(session)
    _, member = await _somebody(member_id, agent, agencies)
    if await agencies.is_last_owner(member):
        raise _refusal("last_owner")
    await agencies.remove(member)
    await session.commit()


@router.post(
    "/invitations",
    response_model=AgencyInvitationLink,
    status_code=status.HTTP_201_CREATED,
    summary="Make a link for one person",
)
async def invite(
    body: AgencyInvitationCreate,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> AgencyInvitationLink:
    """The owner sends the link themselves, so it works where no mail is set up."""
    agencies = AgencyRepository(session)
    me = await _owned(agent, agencies)
    if len(await agencies.invitations(me.agency_id)) >= MAX_INVITATIONS:
        raise _refusal("too_many")
    token = secrets.token_urlsafe(32)
    invitation = await agencies.invite(me, body.role, token)
    await session.commit()
    return AgencyInvitationLink(
        id=invitation.id, role=body.role, expires_at=invitation.expires_at, token=token
    )


@router.delete(
    "/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Take a link back",
)
async def take_invitation_back(
    invitation_id: str,
    agent: User = Depends(get_current_agent),
    session: AsyncSession = Depends(get_db),
) -> None:
    agencies = AgencyRepository(session)
    me = await _owned(agent, agencies)
    if not await agencies.take_back(me.agency_id, invitation_id):
        raise _refusal("no_invitation")
    await session.commit()


async def _invitation(token: str, agencies: AgencyRepository) -> AgencyInvitation:
    invitation = await agencies.invitation(token)
    if invitation is None:
        raise _refusal("no_invitation")
    return invitation


@router.post(
    "/join/preview", response_model=AgencyInvitationPreview, summary="See what a link opens"
)
async def see_invitation(
    body: AgencyJoin,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> AgencyInvitationPreview:
    """What accepting the link would do. It changes nothing.

    The secret is in the body, here and below: an address is written down by the
    server, by a proxy and in the record of actions.
    """
    invitation = await _invitation(body.token, AgencyRepository(session))
    return AgencyInvitationPreview(agency_name=invitation.agency.name, role=invitation.role)


@router.post("/join", response_model=AgencyResponse, summary="Accept a link")
async def join_agency(
    body: AgencyJoin,
    user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_db),
) -> AgencyResponse:
    """Join the agency. The link is used up, and an account without a workspace gets one."""
    agencies = AgencyRepository(session)
    if await agencies.membership(user.id):
        raise _refusal("already_member")
    invitation = await _invitation(body.token, agencies)
    agency_id, role = invitation.agency_id, invitation.role
    # Not a member yet, so the database would hide the agency from them.
    async with as_the_system(session):
        # One person at a time, or two of them take the last place.
        await agencies.lock(agency_id)
        if not await extensions.agree("may_join_agency", session, agency_id, user):
            raise _refusal("may_not_join")
        start_as_agent(user)
        # Two people with one link: the one who takes it out is the one who joins.
        if not await agencies.take_back(agency_id, invitation.id):
            raise _refusal("no_invitation")
        try:
            await agencies.add(agency_id, user.id, role)
            await session.commit()
        except IntegrityError as exc:
            raise _refusal("already_member") from exc
    return await _seen_by(user, agencies)
