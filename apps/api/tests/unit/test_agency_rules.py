"""The rules of an agency, one at a time and without the web around them."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps.auth import refuse_a_viewer
from api.routers import agency, agent_analytics
from api.routers.leads.management import _cell, export_leads
from db.agency_repos import AgencyRepository, close_what_nobody_owns
from db.lead_repos import AgentAssignmentRepository, LeadRepository
from db.models import Agency, AgencyInvitation, AgencyMember, AgentAssignment, AgentProperty, User
from db.repositories import UserRepository
from db.schemas.agency import (
    AgencyCreate,
    AgencyInvitationCreate,
    AgencyJoin,
    AgencyMemberUpdate,
    AgencyResponse,
)
from db.schemas.workspace import ListingQuery
from services.agent_performance import AgentPerformanceService


@pytest.fixture
async def people(db_session: AsyncSession) -> dict[str, User]:
    users = UserRepository(db_session)
    roles = {"olga": "admin", "anna": "agent", "ben": "agent", "carl": "user"}
    return {
        name: await users.create(f"{name}@example.com", full_name=name.title(), role=role)
        for name, role in roles.items()
    }


@pytest.fixture
async def olga(db_session, people: dict[str, User]) -> User:
    """The owner of an open agency."""
    await agency.open_agency(AgencyCreate(name="Dom"), agent=people["olga"], session=db_session)
    return people["olga"]


async def _link(session, owner: User, role: str = "agent") -> str:
    body = AgencyInvitationCreate(role=role)
    return str((await agency.invite(body, agent=owner, session=session)).token)


async def _join(session, user: User, token: str) -> AgencyResponse:
    return await agency.join_agency(AgencyJoin(token=token), user=user, session=session)


async def _let_in(session, owner: User, user: User, role: str = "agent") -> str:
    """Let somebody in, and say which membership is theirs."""
    seen = await _join(session, user, await _link(session, owner, role))
    return next(member.id for member in seen.members if member.me)


async def _refused(call) -> str:
    with pytest.raises(HTTPException) as refusal:
        await call
    return str(refusal.value.detail["code"])  # type: ignore[index]


async def test_an_owner_lets_somebody_in_and_out_again(db_session, people, olga):
    anna = await _let_in(db_session, olga, people["anna"])
    seen = await agency.get_agency(agent=olga, session=db_session)
    assert [(m.name, m.email, m.role) for m in seen.members] == [
        ("Olga", "olga@example.com", "owner"),
        ("Anna", "anna@example.com", "agent"),
    ]

    changed = await agency.change_role(
        anna, AgencyMemberUpdate(role="viewer"), agent=olga, session=db_session
    )
    assert changed.role == "viewer"
    with pytest.raises(HTTPException) as refusal:
        await refuse_a_viewer(user=people["anna"], session=db_session)
    assert refusal.value.status_code == 403
    await refuse_a_viewer(user=people["ben"], session=db_session)

    await agency.remove_member(anna, agent=olga, session=db_session)
    alone = await agency.get_agency(agent=people["anna"], session=db_session)
    assert (alone.agency, alone.may_open) == (None, False)


async def test_two_people_with_one_link(db_session, people, olga, monkeypatch):
    """Both opened the page before either pressed the button."""
    token = await _link(db_session, olga)
    waiting = await AgencyRepository(db_session).invitation(token)
    await _join(db_session, people["anna"], token)

    async def as_it_was(self, _token):
        return waiting

    monkeypatch.setattr(AgencyRepository, "invitation", as_it_was)

    assert await _refused(_join(db_session, people["ben"], token)) == "no_invitation"


async def test_one_person_with_two_tabs(db_session, people, olga, monkeypatch):
    first, second = [await _link(db_session, olga) for _ in range(2)]
    await _join(db_session, people["anna"], first)

    async def not_yet(self, _user_id):
        return None

    monkeypatch.setattr(AgencyRepository, "membership", not_yet)

    assert await _refused(_join(db_session, people["anna"], second)) == "already_member"


async def test_two_administrators_open_it_at_once(db_session, people, olga, monkeypatch):
    people["anna"].role = "admin"

    async def not_yet(self):
        return False

    monkeypatch.setattr(AgencyRepository, "exists", not_yet)

    opened = agency.open_agency(
        AgencyCreate(name="Klucz"), agent=people["anna"], session=db_session
    )
    assert await _refused(opened) == "exists"


async def test_two_owners_step_down_at_once(db_session, people, olga, monkeypatch):
    """The second one waits for the first, and is asked again who they are."""
    mine = (await agency.get_agency(agent=olga, session=db_session)).members[0].id
    ben = await _let_in(db_session, olga, people["ben"])
    owner = AgencyMemberUpdate(role="owner")
    await agency.change_role(ben, owner, agent=olga, session=db_session)
    wait = AgencyRepository.lock

    async def after_the_other(self, agency_id):
        await wait(self, agency_id)
        await db_session.execute(
            AgencyMember.__table__.update().where(AgencyMember.id == mine).values(role="agent")
        )

    monkeypatch.setattr(AgencyRepository, "lock", after_the_other)

    removes = agency.remove_member(ben, agent=olga, session=db_session)
    assert await _refused(removes) == "owner_only"
    leaves = agency.remove_member(ben, agent=people["ben"], session=db_session)
    assert await _refused(leaves) == "last_owner"


async def test_who_may_not_touch_the_agency(db_session, people, olga):
    anna = await _let_in(db_session, olga, people["anna"])
    viewer = AgencyMemberUpdate(role="viewer")
    asked = {
        "owner_only": agency.change_role(anna, viewer, agent=people["anna"], session=db_session),
        "no_agency": agency.close_agency(agent=people["ben"], session=db_session),
        "no_member": agency.remove_member("nobody", agent=olga, session=db_session),
        "no_invitation": agency.take_invitation_back("none", agent=olga, session=db_session),
        "not_administrator": agency.open_agency(
            AgencyCreate(name="Klucz"), agent=people["ben"], session=db_session
        ),
        "already_member": agency.open_agency(
            AgencyCreate(name="Klucz"), agent=olga, session=db_session
        ),
    }
    for code, call in asked.items():
        assert await _refused(call) == code


async def test_a_link_is_seen_taken_back_and_counted(db_session, olga, monkeypatch):
    token = await _link(db_session, olga, "viewer")
    seen = await agency.see_invitation(AgencyJoin(token=token), user=olga, session=db_session)
    assert (seen.agency_name, seen.role) == ("Dom", "viewer")

    monkeypatch.setattr(agency, "MAX_INVITATIONS", 1)
    assert await _refused(_link(db_session, olga)) == "too_many"

    [waiting] = (await agency.get_agency(agent=olga, session=db_session)).invitations
    await agency.take_invitation_back(waiting.id, agent=olga, session=db_session)
    gone = agency.see_invitation(AgencyJoin(token=token), user=olga, session=db_session)
    assert await _refused(gone) == "no_invitation"


async def test_a_new_link_sweeps_the_dead_ones_away(db_session, olga):
    await _link(db_session, olga)
    [old] = (await db_session.scalars(select(AgencyInvitation))).all()
    old.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.flush()

    await _link(db_session, olga)

    left = (await db_session.scalars(select(AgencyInvitation.id))).all()
    assert len(left) == 1 and left != [old.id]


async def test_colleagues_see_each_others_listings_until_it_is_closed(db_session, people, olga):
    await _let_in(db_session, olga, people["anna"])
    for name in ("anna", "ben"):
        row = AgentProperty(user_id=people[name].id, city="Kraków", title=name, details={})
        db_session.add(row)
    await db_session.flush()

    async def seen(q=None):
        return await agency.list_agency_properties(
            ListingQuery(q=q), agent=olga, session=db_session
        )

    assert [(row.agent_name, row.title) for row in (await seen()).items] == [("Anna", "anna")]
    assert (await seen("Łódź")).total == 0

    await agency.close_agency(agent=olga, session=db_session)
    assert await _refused(seen()) == "no_agency"
    assert len((await db_session.scalars(select(AgentProperty.id))).all()) == 2


async def test_an_account_takes_only_an_agency_nobody_else_owns(db_session, people, olga):
    await _let_in(db_session, olga, people["anna"])

    await close_what_nobody_owns(db_session, people["ben"].id)
    await close_what_nobody_owns(db_session, people["anna"].id)
    assert await db_session.scalar(select(Agency.name)) == "Dom"

    await close_what_nobody_owns(db_session, olga.id)
    assert await db_session.scalar(select(Agency.name)) is None


async def test_the_figures_an_owner_reads_are_of_who_works_there(db_session, people, olga):
    olga.role = "agent"
    await db_session.flush()
    await _let_in(db_session, olga, people["anna"])
    await _let_in(db_session, olga, people["carl"], "viewer")

    team = await agent_analytics._team_of(olga, db_session)
    needing = await AgentPerformanceService(db_session).get_agents_needing_support(**team)
    best = await AgentPerformanceService(db_session).get_top_performers(**team)

    assert {row["agent_name"] for row in needing} == {"Olga", "Anna"}
    assert {row["agent_name"] for row in best} == {"Olga", "Anna"}
    assert len(team["agent_ids"]) == 2
    people["ben"].role = "admin"
    assert await agent_analytics._team_of(people["ben"], db_session) == {}
    with pytest.raises(HTTPException) as refusal:
        await agent_analytics._team_of(people["anna"], db_session)
    assert refusal.value.status_code == 403


async def test_a_lead_has_one_agent_and_the_one_before_is_remembered(db_session, people):
    leads, given = LeadRepository(db_session), AgentAssignmentRepository(db_session)
    lead = await leads.create(visitor_id="visitor", name="=1+1", phone="+48 600 100 200")
    for name in ("anna", "ben"):
        await given.assign_lead_to_agent(lead.id, people[name].id, assigned_by=people["olga"].id)

    assert await leads.count(agent_id=people["anna"].id) == 0
    assert [row.id for row in await leads.get_list(agent_id=people["ben"].id)] == [lead.id]
    query = select(AgentAssignment).where(AgentAssignment.agent_id == people["anna"].id)
    before = await db_session.scalar(query.execution_options(populate_existing=True))
    assert (before.is_active, before.unassigned_by) == (False, people["olga"].id)
    assert before.unassigned_at is not None

    file = await export_leads(
        lead_status=None, score_min=None, user=people["ben"], session=db_session
    )
    text = "".join([str(part) async for part in file.body_iterator])
    assert "'=1+1" in text and ",+48 600 100 200," in text
    with pytest.raises(HTTPException):
        await export_leads(
            lead_status=None, score_min=None, user=people["carl"], session=db_session
        )


@pytest.mark.parametrize(
    "typed, written", [(None, ""), ("Ewa", "Ewa"), ("-5", "-5"), ("-5+A1", "'-5+A1"), ("@x", "'@x")]
)
def test_a_cell_is_text(typed, written):
    assert _cell(typed) == written
