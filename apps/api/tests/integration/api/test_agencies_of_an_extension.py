"""An extension decides who opens an agency and who joins, and hears when one is gone."""

import asyncio
from collections.abc import Awaitable, Callable
from types import ModuleType
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import extensions
from db.agency_repos import THE_AGENCY, AgencyRepository
from db.models import Agency, AgencyInvitation, AgencyMember, AgentProperty, User
from services.account_data import delete_account

from .whole_site import WholeSite, whole_site

Install = Callable[..., None]


@pytest.fixture
async def site(tmp_path, monkeypatch):
    async with whole_site(tmp_path, monkeypatch) as site:
        await site.settle(olga="admin", anna="agent", ben="agent", carl="user", dora="agent")
        yield site


@pytest.fixture
def install(monkeypatch) -> Install:
    """Install extensions, each with the parts that are named."""

    def _install(*packages: dict[str, Any]) -> None:
        found = []
        for number, parts in enumerate(packages):
            module = ModuleType(f"plus{number}")
            vars(module).update(parts)
            found.append(extensions.Extension(module.__name__, module, ()))
        monkeypatch.setattr(extensions, "load", lambda: tuple(found))

    return _install


async def everybody(*_: Any) -> bool:
    return True


async def nobody(*_: Any) -> bool:
    return False


async def three_people(session: AsyncSession, agency_id: str, user: User) -> bool:
    here = select(func.count(AgencyMember.id)).where(AgencyMember.agency_id == agency_id)
    return bool((await session.scalar(here) or 0) < 3)


async def _open(site: WholeSite, person: str, name: str = "Dom"):
    return await site.as_(person, "POST", "/agency", json={"name": name})


async def _link(site: WholeSite, owner: str) -> str:
    made = await site.as_(owner, "POST", "/agency/invitations", json={"role": "agent"})
    assert made.status_code == 201, made.text
    return str(made.json()["token"])


async def _join(site: WholeSite, owner: str, person: str):
    token = await _link(site, owner)
    return await site.as_(person, "POST", "/agency/join", json={"token": token})


async def _count(site: WholeSite, model: Any) -> int:
    async with site.sessions() as session:
        return int(await session.scalar(select(func.count()).select_from(model)) or 0)


async def _agency_of(site: WholeSite, person: str) -> str | None:
    async with site.sessions() as session:
        member = await AgencyRepository(session).membership(person)
        return member.agency_id if member else None


async def _all_told() -> None:
    await asyncio.wait_for(asyncio.gather(*extensions.being_told), timeout=10)


def _code(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _errors(caplog: Any) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name == "extensions"]


# Who opens one


async def test_an_extension_lets_two_agencies_work_side_by_side(site, install):
    install({"may_open_agency": everybody, "may_join_agency": three_people})
    assert (await site.as_("anna", "GET", "/agency")).json()["may_open"] is True

    for person in ("anna", "ben"):
        opened = await _open(site, person, name=f"Of {person}")
        assert opened.status_code == 201, opened.text
        assert (opened.json()["my_role"], len(opened.json()["members"])) == ("owner", 1)

    first, second = await _agency_of(site, "anna"), await _agency_of(site, "ben")
    assert first != second
    assert THE_AGENCY not in (first, second)
    assert _code(await _open(site, "anna")) == (409, "already_member")


async def test_without_an_extension_the_second_agency_is_refused(site, install):
    install({"account_created": everybody})
    opened = await _open(site, "olga")
    assert opened.status_code == 201, opened.text
    assert await _agency_of(site, "olga") == THE_AGENCY
    async with site.sessions() as session:
        (await session.get_one(User, "ben")).role = "admin"
        await session.commit()

    assert (await site.as_("ben", "GET", "/agency")).json()["may_open"] is False
    assert _code(await _open(site, "ben")) == (409, "exists")
    assert _code(await _open(site, "anna")) == (403, "not_administrator")
    assert await _count(site, Agency) == 1


async def test_an_agency_that_was_there_before_keeps_its_id_and_its_people(site, install):
    await _open(site, "olga")
    assert (await _join(site, "olga", "anna")).status_code == 200

    install({"may_open_agency": everybody})
    assert (await _open(site, "ben")).status_code == 201

    assert await _agency_of(site, "olga") == await _agency_of(site, "anna") == THE_AGENCY
    assert await _agency_of(site, "ben") != THE_AGENCY
    # And when the extension is taken away again, both stay and nobody opens a third.
    install()
    assert await _agency_of(site, "ben") is not None
    async with site.sessions() as session:
        (await session.get_one(User, "dora")).role = "admin"
        await session.commit()
    assert _code(await _open(site, "dora")) == (409, "exists")


async def test_the_administrator_asks_the_extension_as_well(site, install):
    install({"may_open_agency": nobody})

    assert (await site.as_("olga", "GET", "/agency")).json()["may_open"] is False
    assert _code(await _open(site, "olga")) == (403, "may_not_open")
    assert await _count(site, Agency) == 0


async def test_every_extension_has_to_agree(site, install):
    install({"may_open_agency": everybody}, {}, {"may_open_agency": nobody})
    assert _code(await _open(site, "anna")) == (403, "may_not_open")

    install({"may_open_agency": everybody}, {"may_join_agency": everybody})
    assert (await _open(site, "anna")).status_code == 201
    install({"may_join_agency": nobody}, {"may_join_agency": everybody})
    assert _code(await _join(site, "anna", "ben")) == (403, "may_not_join")


async def _fails(*_: Any) -> bool:
    raise RuntimeError("anna@example.com\nis in a line of her own")


async def _says_nothing(*_: Any) -> None:
    return None


@pytest.mark.parametrize("answer", [_fails, _says_nothing])
async def test_no_answer_is_a_refusal(site, install, caplog, answer):
    await _open(site, "olga")
    install({"may_open_agency": answer, "may_join_agency": answer})

    assert (await site.as_("anna", "GET", "/agency")).json()["may_open"] is False
    assert _code(await _open(site, "anna")) == (403, "may_not_open")
    assert _code(await _join(site, "olga", "anna")) == (403, "may_not_join")

    assert await _count(site, Agency) == 1
    logged = _errors(caplog)
    assert len(logged) == (3 if answer is _fails else 0)
    assert all("plus0" in line and "RuntimeError" in line for line in logged)
    assert "anna@example.com" not in "".join(logged)


# Who joins


async def test_an_extension_refuses_the_fourth_person_and_the_link_stays(site, install):
    install({"may_open_agency": everybody, "may_join_agency": three_people})
    await _open(site, "anna")
    for person in ("ben", "dora"):
        assert (await _join(site, "anna", person)).status_code == 200
    token = await _link(site, "anna")

    refused = await site.as_("carl", "POST", "/agency/join", json={"token": token})

    assert _code(refused) == (403, "may_not_join")
    async with site.sessions() as session:
        assert (await session.get_one(User, "carl")).role == "user", "nothing of it was kept"
    assert await _count(site, AgencyInvitation) == 1
    ben = next(
        member["id"]
        for member in (await site.as_("ben", "GET", "/agency")).json()["members"]
        if member["me"]
    )
    assert (await site.as_("ben", "DELETE", f"/agency/members/{ben}")).status_code == 204
    joined = await site.as_("carl", "POST", "/agency/join", json={"token": token})
    assert joined.status_code == 200, joined.text


def _slowly(decision: Callable[..., Awaitable[bool]]) -> Callable[..., Awaitable[bool]]:
    """Answer late, so that the other one has asked by then."""

    async def decide(*given: Any) -> bool:
        answer = await decision(*given)
        await asyncio.sleep(0.5)
        return answer

    return decide


async def test_two_people_do_not_take_the_last_place_at_once(site, install):
    install({"may_open_agency": everybody, "may_join_agency": _slowly(three_people)})
    await _open(site, "anna")
    assert (await _join(site, "anna", "ben")).status_code == 200
    links = [await _link(site, "anna") for _ in range(2)]

    answers = await asyncio.gather(
        *(
            site.as_(person, "POST", "/agency/join", json={"token": token})
            for person, token in zip(("carl", "dora"), links, strict=True)
        )
    )

    assert sorted(answer.status_code for answer in answers) == [200, 403], [
        answer.text for answer in answers
    ]
    assert await _count(site, AgencyMember) == 3


async def test_two_people_do_not_open_the_last_agency_at_once(site, install):
    async def one(session: AsyncSession, user: User) -> bool:
        return not await session.scalar(select(func.count()).select_from(Agency))

    install({"may_open_agency": _slowly(one)})

    answers = await asyncio.gather(*(_open(site, person) for person in ("anna", "ben")))

    assert sorted(answer.status_code for answer in answers) == [201, 403]
    assert await _count(site, Agency) == 1


async def test_one_person_with_two_tabs_opens_one(site, install):
    install({"may_open_agency": _slowly(everybody)})

    answers = await asyncio.gather(*(_open(site, "anna") for _ in range(2)))

    assert sorted(answer.status_code for answer in answers) == [201, 409]
    refused = max(answers, key=lambda answer: answer.status_code)
    assert _code(refused) == (409, "already_member")
    assert await _count(site, Agency) == 1


async def test_two_administrators_do_not_open_two(site, install):
    """The default edition, where the primary key is the guard."""
    install()
    async with site.sessions() as session:
        (await session.get_one(User, "anna")).role = "admin"
        await session.commit()

    answers = await asyncio.gather(*(_open(site, person) for person in ("olga", "anna")))

    assert sorted(answer.status_code for answer in answers) == [201, 409]
    assert await _count(site, Agency) == 1


async def test_two_owners_do_not_leave_at_once(site, install):
    """The default edition: an agency is never left without an owner."""
    install()
    await _open(site, "olga")
    await _join(site, "olga", "anna")
    members = {
        member["name"]: member["id"]
        for member in (await site.as_("olga", "GET", "/agency")).json()["members"]
    }
    made = await site.as_(
        "olga", "PATCH", f"/agency/members/{members['Anna']}", json={"role": "owner"}
    )
    assert made.status_code == 200

    answers = await asyncio.gather(
        *(
            site.as_(name.lower(), "DELETE", f"/agency/members/{member_id}")
            for name, member_id in members.items()
        )
    )

    assert sorted(answer.status_code for answer in answers) == [204, 409]
    assert await _count(site, AgencyMember) == 1


# Who is gone


@pytest.fixture
def told(site, install) -> list[Any]:
    """What a probe was told, and whether the row was gone by then."""
    heard: list[Any] = []

    async def account_deleted(account: extensions.Account) -> None:
        async with site.sessions() as session:
            heard.append((account, await session.get(User, account.id)))

    async def agency_closed(agency: extensions.Agency) -> None:
        async with site.sessions() as session:
            heard.append((agency, await session.get(Agency, agency.id)))

    install(
        {
            "may_open_agency": everybody,
            "account_deleted": account_deleted,
            "agency_closed": agency_closed,
        }
    )
    return heard


async def _delete_account(site: WholeSite, person: str):
    return await site.as_(person, "DELETE", "/profile", json={"email": f"{person}@example.com"})


ANNA = extensions.Account(id="anna", email="anna@example.com", role="agent", language="en")


async def test_a_deleted_account_is_told_once_after_the_commit(site, told):
    refused = await site.as_("anna", "DELETE", "/profile", json={"email": "ben@example.com"})
    await _all_told()
    assert (refused.status_code, told) == (400, [])

    assert (await _delete_account(site, "anna")).status_code == 204
    await _all_told()

    assert told == [(ANNA, None)]


async def test_the_last_owner_takes_the_agency_along(site, told):
    await _open(site, "anna")
    await _join(site, "anna", "ben")
    agency_id = await _agency_of(site, "anna")
    assert (await _delete_account(site, "ben")).status_code == 204
    await _all_told()
    assert [gone.id for gone, _ in told] == ["ben"], "the agency still has its owner"

    assert (await _delete_account(site, "anna")).status_code == 204
    await _all_told()

    assert len(told) == 3
    assert (extensions.Agency(id=agency_id), None) in told
    assert (ANNA, None) in told


async def test_a_closed_agency_is_told_once_after_the_commit(site, told):
    await _open(site, "anna")
    agency_id = await _agency_of(site, "anna")

    closed = await asyncio.gather(*(site.as_("anna", "DELETE", "/agency") for _ in range(2)))
    await _all_told()

    assert 204 in {answer.status_code for answer in closed}
    assert told == [(extensions.Agency(id=agency_id), None)]


async def test_a_handler_that_fails_leaves_the_deletion_done(site, install, caplog):
    heard = []

    async def works(gone: Any) -> None:
        heard.append(gone.id)

    install(
        {"may_open_agency": everybody, "account_deleted": _fails, "agency_closed": _fails},
        {"account_deleted": works, "agency_closed": works},
    )
    await _open(site, "anna")
    agency_id = await _agency_of(site, "anna")

    assert (await _delete_account(site, "anna")).status_code == 204
    await _all_told()

    assert sorted(heard) == sorted(["anna", agency_id])
    assert await _count(site, Agency) == 0
    async with site.sessions() as session:
        assert await session.get(User, "anna") is None
    logged = _errors(caplog)
    assert len(logged) == 2
    assert all("plus0" in line and "RuntimeError" in line for line in logged)
    assert "example.com" not in "".join(logged)


async def test_a_deletion_that_was_rolled_back_is_not_told(site, told):
    await _open(site, "anna")
    async with site.sessions() as session:
        anna = await session.get_one(User, "anna")
        await delete_account(session, anna)
        await session.rollback()
        extensions.tell(session)
        await _all_told()
        assert told == []

        # The second attempt is stored, and told once.
        await delete_account(session, await session.get_one(User, "anna"))
        await session.commit()
        extensions.tell(session)
        extensions.tell(session)
    await _all_told()

    assert sorted(type(gone).__name__ for gone, _ in told) == ["Account", "Agency"]


async def test_without_an_extension_nothing_is_noted(site, install):
    install()
    await _open(site, "olga")
    async with site.sessions() as session:
        await delete_account(session, await session.get_one(User, "olga"))
        assert session.info == {}


async def test_the_listings_stay_when_an_agency_closes(site, told):
    await _open(site, "anna")
    await _join(site, "anna", "ben")
    async with site.sessions() as session:
        session.add(AgentProperty(user_id="ben", city="Kraków", details={}))
        await session.commit()

    await _delete_account(site, "anna")

    assert (await site.as_("ben", "GET", "/me/properties")).json()["total"] == 1
