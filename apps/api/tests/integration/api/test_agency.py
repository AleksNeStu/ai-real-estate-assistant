"""An agency: who opens it, who joins, who leaves, and what stays theirs."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from api.routers import agency, own_properties, shortlists
from db.models import Agency, AgencyInvitation, AgencyMember, AgentProperty, User

from .office import open_site

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def site(db_session):
    routers = [agency.router, own_properties.router, shortlists.router]
    async with open_site(db_session, routers) as site:
        yield site


async def _open(site, person: str = "olga"):
    return await site.as_(person, "POST", "/agency", json={"name": "  Dom i Klucz  "})


async def _invite(site, role: str = "agent", person: str = "olga") -> str:
    response = await site.as_(person, "POST", "/agency/invitations", json={"role": role})
    assert response.status_code == 201, response.text
    return str(response.json()["token"])


async def _join(site, person: str, role: str = "agent"):
    token = await _invite(site, role)
    response = await site.as_(person, "POST", "/agency/join", json={"token": token})
    assert response.status_code == 200, response.text
    return response.json()


async def _seen(site, person: str) -> dict:
    response = await site.as_(person, "GET", "/agency")
    assert response.status_code == 200, response.text
    return dict(response.json())


async def _member(site, name: str) -> str:
    members = (await _seen(site, "olga"))["members"]
    return str(next(m["id"] for m in members if m["name"] == name))


def _code(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


async def _count(session, model) -> int:
    return int(await session.scalar(select(func.count()).select_from(model)) or 0)


async def test_whoever_runs_the_installation_opens_the_agency_and_owns_it(site):
    assert (await _seen(site, "olga"))["may_open"] is True

    response = await _open(site)

    assert response.status_code == 201, response.text
    seen = response.json()
    assert (seen["agency"]["name"], seen["my_role"], seen["may_open"]) == (
        "Dom i Klucz",
        "owner",
        False,
    )
    assert [(m["name"], m["role"], m["me"]) for m in seen["members"]] == [("Olga", "owner", True)]
    assert seen == await _seen(site, "olga")


async def test_an_agent_who_signed_up_does_not_open_it(site):
    """Anybody signs up, so anybody could take the one agency there is."""
    assert _code(await _open(site, "anna")) == (403, "not_administrator")
    assert await _seen(site, "anna") == {
        "agency": None,
        "my_role": None,
        "may_open": False,
        "members": [],
        "invitations": [],
    }


async def test_an_address_the_installation_lists_is_enough(site, monkeypatch):
    from api.deps import auth

    listed = type("Settings", (), {"admin_emails": ["Anna@example.com"]})()
    monkeypatch.setattr(auth, "get_settings", lambda: listed)

    assert (await _open(site, "anna")).status_code == 201


async def test_the_account_every_visitor_of_a_demo_shares_opens_nothing(site, db_session):
    site.people["olga"].email = "demo@example.com"

    assert (await _open(site)).status_code == 403
    assert await _count(db_session, Agency) == 0


async def test_there_is_one_agency(site):
    await _open(site)
    assert _code(await _open(site)) == (409, "already_member")

    site.people["anna"].role = "admin"
    assert (await _seen(site, "anna"))["may_open"] is False
    assert _code(await _open(site, "anna")) == (409, "exists")


async def test_two_strangers_are_not_colleagues(site, db_session):
    """An agency exists, and the people who were not asked in know nothing of it."""
    await _open(site)
    await _join(site, "ben")

    assert (await _seen(site, "anna"))["members"] == []
    assert _code(await site.as_("anna", "GET", "/agency/properties")) == (404, "no_agency")
    assert (await site.as_("carl", "GET", "/agency")).status_code == 403


async def test_a_link_shows_what_it_opens_and_works_once(site, db_session):
    await _open(site)
    token = await _invite(site, "viewer")
    stored = await db_session.scalar(select(AgencyInvitation.token_hash))
    assert token not in stored

    shown = await site.as_("carl", "POST", "/agency/join/preview", json={"token": token})
    assert shown.json() == {"agency_name": "Dom i Klucz", "role": "viewer"}

    joined = await site.as_("carl", "POST", "/agency/join", json={"token": token})
    assert (joined.status_code, joined.json()["my_role"]) == (200, "viewer")
    assert site.people["carl"].role == "agent"

    for path in ("/agency/join/preview", "/agency/join"):
        again = await site.as_("anna", "POST", path, json={"token": token})
        assert _code(again) == (404, "no_invitation")


async def test_a_link_dies_with_its_week_and_with_its_author(site, db_session):
    await _open(site)
    late, demoted = await _invite(site), None
    await db_session.execute(
        update(AgencyInvitation).values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    assert _code(await site.as_("anna", "POST", "/agency/join", json={"token": late})) == (
        404,
        "no_invitation",
    )

    await _join(site, "ben")
    ben = await _member(site, "Ben")
    await site.as_("olga", "PATCH", f"/agency/members/{ben}", json={"role": "owner"})
    demoted = await _invite(site, person="ben")
    await site.as_("olga", "PATCH", f"/agency/members/{ben}", json={"role": "agent"})
    assert _code(await site.as_("anna", "POST", "/agency/join", json={"token": demoted})) == (
        404,
        "no_invitation",
    )


async def test_a_link_can_be_taken_back(site):
    await _open(site)
    token = await _invite(site)
    [waiting] = (await _seen(site, "olga"))["invitations"]
    assert "token" not in waiting

    response = await site.as_("olga", "DELETE", f"/agency/invitations/{waiting['id']}")

    assert response.status_code == 204
    seen = await site.as_("anna", "POST", "/agency/join/preview", json={"token": token})
    assert seen.status_code == 404
    gone = await site.as_("olga", "DELETE", f"/agency/invitations/{waiting['id']}")
    assert _code(gone) == (404, "no_invitation")


async def test_a_link_never_makes_an_owner(site):
    await _open(site)

    response = await site.as_("olga", "POST", "/agency/invitations", json={"role": "owner"})

    assert response.status_code == 422


async def test_twenty_links_wait_at_once_and_a_dead_one_does_not_count(site, db_session):
    await _open(site)
    for _ in range(20):
        await _invite(site)
    refused = await site.as_("olga", "POST", "/agency/invitations", json={"role": "agent"})
    assert _code(refused) == (409, "too_many")

    await db_session.execute(
        update(AgencyInvitation).values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    await _invite(site)
    assert await _count(db_session, AgencyInvitation) == 1


async def test_nobody_joins_twice_and_a_refusal_keeps_the_link(site):
    await _open(site)
    await _join(site, "anna")
    token = await _invite(site)

    again = await site.as_("anna", "POST", "/agency/join", json={"token": token})

    assert _code(again) == (409, "already_member")
    assert (await site.as_("ben", "POST", "/agency/join", json={"token": token})).status_code == 200


@pytest.mark.parametrize("trouble", ["a role without a desk", "the shared demo account"])
async def test_who_cannot_have_a_desk_does_not_join(site, trouble):
    await _open(site)
    token = await _invite(site)
    if trouble == "a role without a desk":
        site.people["carl"].role = "read_only"
    else:
        site.people["carl"].email = "demo@example.com"

    refused = await site.as_("carl", "POST", "/agency/join", json={"token": token})

    assert refused.status_code == 403


async def test_an_owner_sees_addresses_and_a_colleague_sees_names(site):
    await _open(site)
    await _join(site, "anna")

    owner, colleague = await _seen(site, "olga"), await _seen(site, "anna")

    assert {m["email"] for m in owner["members"]} == {"olga@example.com", "anna@example.com"}
    assert {m["name"] for m in colleague["members"]} == {"Olga", "Anna"}
    assert {m["email"] for m in colleague["members"]} == {None}
    await _invite(site)
    assert (await _seen(site, "anna"))["invitations"] == []


async def test_the_last_owner_stays_until_there_is_another(site):
    await _open(site)
    await _join(site, "anna")
    olga, anna = await _member(site, "Olga"), await _member(site, "Anna")

    leaves = await site.as_("olga", "DELETE", f"/agency/members/{olga}")
    steps_down = await site.as_("olga", "PATCH", f"/agency/members/{olga}", json={"role": "viewer"})
    assert _code(leaves) == _code(steps_down) == (409, "last_owner")

    promoted = await site.as_("olga", "PATCH", f"/agency/members/{anna}", json={"role": "owner"})
    assert (promoted.status_code, promoted.json()["role"]) == (200, "owner")
    assert (await site.as_("olga", "DELETE", f"/agency/members/{olga}")).status_code == 204
    assert (await _seen(site, "anna"))["my_role"] == "owner"
    assert (await _seen(site, "olga"))["my_role"] is None


async def test_leaving_and_closing_take_nobody_s_listings(site, db_session):
    await _open(site)
    for person in ("anna", "ben"):
        await _join(site, person)
        db_session.add(AgentProperty(user_id=person, city="Kraków", title=person, details={}))
    await db_session.flush()

    anna = next(m["id"] for m in (await _seen(site, "anna"))["members"] if m["me"])
    assert (await site.as_("anna", "DELETE", f"/agency/members/{anna}")).status_code == 204
    assert (await site.as_("anna", "GET", "/me/properties")).json()["total"] == 1

    assert _code(await site.as_("ben", "DELETE", "/agency")) == (403, "owner_only")
    assert (await site.as_("olga", "DELETE", "/agency")).status_code == 204
    for model in (Agency, AgencyMember, AgencyInvitation):
        assert await _count(db_session, model) == 0
    assert (await site.as_("ben", "GET", "/me/properties")).json()["total"] == 1
    assert (await _open(site)).status_code == 201


async def test_colleagues_see_whose_listing_it_is(site, db_session):
    await _open(site)
    for person in ("anna", "ben"):
        await _join(site, person)
    for person, city in (("anna", "Kraków"), ("ben", "Łódź"), ("carl", "Gdańsk")):
        db_session.add(AgentProperty(user_id=person, city=city, title=city, details={"floor": 2}))
    await db_session.flush()

    response = await site.as_("anna", "GET", "/agency/properties")

    assert response.status_code == 200, response.text
    [listing] = response.json()["items"]
    assert (listing["agent_name"], listing["city"], listing["floor"]) == ("Ben", "Łódź", 2)
    assert response.json()["total"] == 1
    everything = (await site.as_("olga", "GET", "/agency/properties")).json()
    assert {row["city"] for row in everything["items"]} == {"Kraków", "Łódź"}
    found = (await site.as_("olga", "GET", "/agency/properties?q=krak")).json()
    assert [row["agent_name"] for row in found["items"]] == ["Anna"]
    assert found["cities"] == ["Kraków", "Łódź"]
    in_lodz = (await site.as_("olga", "GET", "/agency/properties?city=lodz&min_rooms=1")).json()
    assert in_lodz["items"] == [], "nobody said how many rooms it has"
    in_lodz = (await site.as_("olga", "GET", "/agency/properties?city=lodz")).json()
    assert [row["agent_name"] for row in in_lodz["items"]] == ["Ben"]


async def _hand_over(site, giver: str, receiver: str, person: str = "olga"):
    path = f"/agency/members/{await _member(site, giver)}/hand-over"
    return await site.as_(person, "POST", path, json={"to": await _member(site, receiver)})


async def _numbers(site, person: str) -> list[str]:
    items = (await site.as_(person, "GET", "/me/properties")).json()["items"]
    return sorted(item["reference"] for item in items)


async def test_the_listings_of_somebody_who_leaves_go_to_a_colleague(site, db_session):
    """All of them, except a number the other one has already: two listings would share it."""
    await _open(site)
    for person in ("anna", "ben"):
        await _join(site, person)
    listing = {"city": "Kraków", "property_type": "house", "listing_type": "sale"}
    for person, number in (("anna", "A-1"), ("anna", "A-2"), ("anna", "S-1"), ("ben", "s-1")):
        made = await site.as_(
            person, "POST", "/me/properties", json={**listing, "reference": number}
        )
        assert made.status_code == 201
    [flat] = (await site.as_("anna", "GET", "/me/properties?q=A-1")).json()["items"]
    made = await site.as_(
        "anna", "POST", "/shortlists", json={"name": "Ewa", "property_ids": [flat["id"]]}
    )

    answer = await _hand_over(site, "Anna", "Ben")

    assert (answer.status_code, answer.json()) == (200, {"moved": 2, "stayed": 1})
    assert await _numbers(site, "ben") == ["A-1", "A-2", "s-1"]
    assert await _numbers(site, "anna") == ["S-1"]
    path = f"/me/properties/{flat['id']}"
    assert (await site.as_("ben", "PATCH", path, json={"price": 1})).status_code == 200
    assert (await site.as_("anna", "PATCH", path, json={"price": 2})).status_code == 404
    sent = (await site.as_("anna", "GET", f"/shortlists/{made.json()['id']}")).json()
    assert [item["property"]["reference"] for item in sent["items"]] == ["A-1"]
    again = await _hand_over(site, "Anna", "Ben")
    assert again.json() == {"moved": 0, "stayed": 1}


async def test_who_gives_and_who_receives(site, monkeypatch):
    await _open(site)
    await _join(site, "anna")
    await _join(site, "ben", "viewer")

    assert (await _hand_over(site, "Ben", "Anna")).status_code == 200, "a viewer can give"
    for giver, receiver, code in (
        ("Anna", "Ben", "viewer_receives_nothing"),
        ("Anna", "Anna", "same_member"),
    ):
        refused = await _hand_over(site, giver, receiver)
        assert (refused.status_code, refused.json()["detail"]["code"]) == (409, code)
    path = f"/agency/members/{await _member(site, 'Anna')}/hand-over"
    refused = await site.as_("olga", "POST", path, json={"to": "nobody"})
    assert (refused.status_code, refused.json()["detail"]["code"]) == (404, "no_member")

    listing = {"city": "Kraków", "property_type": "house", "listing_type": "sale"}
    await site.as_("anna", "POST", "/me/properties", json=listing)
    monkeypatch.setattr(agency, "MAX_PROPERTIES", 0)
    assert (await _hand_over(site, "Anna", "Olga")).json()["detail"]["code"] == "no_room"
    assert len((await site.as_("anna", "GET", "/me/properties")).json()["items"]) == 1


async def test_an_agent_who_deleted_their_account_is_no_member(site, db_session):
    await _open(site)
    await _join(site, "anna")
    await db_session.delete(await db_session.get(User, "anna"))
    await db_session.flush()

    assert [m["name"] for m in (await _seen(site, "olga"))["members"]] == ["Olga"]


async def test_no_address_carries_the_secret_of_a_link():
    """An address is written down: by the server, by a proxy, in the record of actions."""
    assert not [route.path for route in agency.router.routes if "token" in route.path]
