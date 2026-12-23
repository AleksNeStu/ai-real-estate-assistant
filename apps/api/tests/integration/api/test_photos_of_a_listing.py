"""The photos of a listing: who puts them there, who sees them, and where they go."""

import io
import zipfile

import pytest
from PIL import Image
from sqlalchemy import func, select

from api.routers import agency, listing_photos, own_properties, shortlists
from config.settings import get_settings
from db.models import AgentPropertyPhoto
from services.account_data import delete_account, export_account

from .office import open_site

pytestmark = pytest.mark.asyncio


def _picture(colour: str = "red", size: tuple[int, int] = (800, 600)) -> bytes:
    file = io.BytesIO()
    Image.new("RGB", size, colour).save(file, "JPEG")
    return file.getvalue()


@pytest.fixture
async def site(db_session):
    modules = (agency, own_properties, listing_photos, shortlists)
    async with open_site(db_session, [module.router for module in modules]) as opened:
        yield opened


async def _flat(site, person: str = "anna", **facts) -> str:
    body = {"city": "Kraków", "property_type": "house", "listing_type": "sale", **facts}
    response = await site.as_(person, "POST", "/me/properties", json=body)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def _add(site, flat: str, person: str | None = "anna", data: bytes | None = None, **form):
    return await site.as_(
        person,
        "POST",
        f"/me/properties/{flat}/photos",
        files={"file": ("a.jpg", _picture() if data is None else data)},
        data=form,
    )


async def _photo(site, flat: str, **form) -> str:
    response = await _add(site, flat, **form)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def _listed(site, person: str = "anna", **query) -> list[dict]:
    response = await site.as_(person, "GET", "/me/properties", params=query)
    assert response.status_code == 200, response.text
    return list(response.json()["items"])


async def test_photos_stand_in_the_order_they_came_and_the_plan_says_it_is_one(site):
    flat = await _flat(site)
    first = await _photo(site, flat)
    plan = await _photo(site, flat, kind="plan", data=_picture("white", (3000, 1500)))

    [listing] = await _listed(site)

    assert listing["photos"] == [
        {"id": first, "kind": "photo", "width": 800, "height": 600},
        {"id": plan, "kind": "plan", "width": 1920, "height": 960},
    ]


async def test_a_photo_is_served_in_two_sizes(site):
    flat = await _flat(site)
    path = f"/me/properties/{flat}/photos/{await _photo(site, flat)}"

    for query, width in (("", 480), ("?size=small", 480), ("?size=large", 800)):
        response = await site.as_("anna", "GET", path + query)
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/jpeg"
        assert Image.open(io.BytesIO(response.content)).width == width
    assert (await site.as_("anna", "GET", f"{path}?size=huge")).status_code == 422


async def test_the_order_is_the_agents_and_the_first_is_the_cover(site):
    flat = await _flat(site)
    one, two, three = [await _photo(site, flat) for _ in range(3)]
    path = f"/me/properties/{flat}/photos"

    moved = await site.as_("anna", "PUT", path, json={"ids": [three, one, two]})

    assert (moved.status_code, [p["id"] for p in moved.json()]) == (200, [three, one, two])
    [listing] = await _listed(site)
    assert [photo["id"] for photo in listing["photos"]] == [three, one, two]
    for wrong in ([one, two], [one, two, two], [one, two, "x"], []):
        refused = await site.as_("anna", "PUT", path, json={"ids": wrong})
        assert (refused.status_code, refused.json()["detail"]["code"]) == (422, "order")
    after = await _photo(site, flat)
    [listing] = await _listed(site)
    assert [photo["id"] for photo in listing["photos"]] == [three, one, two, after]


async def test_a_photo_is_deleted_and_the_others_stay(site):
    flat = await _flat(site)
    one, two = [await _photo(site, flat) for _ in range(2)]
    path = f"/me/properties/{flat}/photos/{one}"

    assert (await site.as_("anna", "DELETE", path)).status_code == 204

    assert (await site.as_("anna", "GET", path)).status_code == 404
    assert (await site.as_("anna", "DELETE", path)).status_code == 404
    [listing] = await _listed(site)
    assert [photo["id"] for photo in listing["photos"]] == [two]


@pytest.mark.parametrize("data, code", [(b"no photo", "not_a_photo"), (b"", "not_a_photo")])
async def test_what_is_no_photo_is_refused_and_leaves_nothing(site, db_session, data, code):
    flat = await _flat(site)

    refused = await _add(site, flat, data=data)

    assert (refused.status_code, refused.json()["detail"]["code"]) == (422, code)
    assert await db_session.scalar(select(func.count(AgentPropertyPhoto.id))) == 0


async def test_a_photo_a_listing_and_an_account_have_a_size(site, monkeypatch):
    flat = await _flat(site)
    monkeypatch.setattr(listing_photos, "MAX_BYTES", 100)
    refused = await _add(site, flat)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (413, "photo_too_large")
    monkeypatch.undo()

    monkeypatch.setattr(listing_photos, "MAX_PHOTOS", 1)
    await _photo(site, flat)
    assert (await _add(site, flat)).json()["detail"]["code"] == "too_many_photos"
    monkeypatch.undo()

    monkeypatch.setattr(get_settings(), "workspace_photos_max_mb", 0)
    other = await _flat(site)
    assert (await _add(site, other)).json()["detail"]["code"] == "no_room"
    assert (await _add(site, await _flat(site, "ben"), "ben")).status_code == 422


async def test_an_installation_has_a_size_however_many_accounts_share_it(site, monkeypatch):
    """Where anybody can sign up, a limit for each of them is no limit."""
    await _photo(site, await _flat(site))
    monkeypatch.setattr(get_settings(), "workspace_photos_total_max_mb", 0)

    refused = await _add(site, await _flat(site, "ben"), "ben")

    assert (refused.status_code, refused.json()["detail"]["code"]) == (507, "no_room_here")


async def test_a_photo_is_seen_by_its_agent_and_by_nobody_else(site):
    flat = await _flat(site)
    photo = await _photo(site, flat)
    path = f"/me/properties/{flat}/photos"

    for person, status in (("ben", 404), ("carl", 403), (None, 401)):
        assert (await site.as_(person, "GET", f"{path}/{photo}")).status_code == status, person
        assert (await _add(site, flat, person)).status_code == status
        moved = await site.as_(person, "PUT", path, json={"ids": [photo]})
        assert moved.status_code == status
        assert (await site.as_(person, "DELETE", f"{path}/{photo}")).status_code == status
    theirs = await _flat(site, "ben")
    crossed = f"/me/properties/{theirs}/photos/{photo}"
    assert (await site.as_("ben", "GET", crossed)).status_code == 404
    assert (await site.as_("ben", "DELETE", crossed)).status_code == 404


async def test_a_colleague_sees_the_photos_until_they_leave(site, db_session):
    from db.agency_repos import AgencyRepository

    flat = await _flat(site)
    path = f"/me/properties/{flat}/photos/{await _photo(site, flat)}"
    repo = AgencyRepository(db_session)
    agency_id = (await repo.open("Dom", "anna")).agency_id
    ben = await repo.add(agency_id, "ben", "viewer")

    [theirs] = (await site.as_("ben", "GET", "/agency/properties")).json()["items"]
    assert len(theirs["photos"]) == 1
    assert (await site.as_("ben", "GET", path)).status_code == 200
    assert (await site.as_("ben", "DELETE", path)).status_code == 403

    await repo.remove(ben)
    assert (await site.as_("ben", "GET", path)).status_code == 404


async def test_photos_go_where_the_listing_goes(site, db_session, monkeypatch):
    from db.agency_repos import AgencyRepository

    flat = await _flat(site)
    path = f"/me/properties/{flat}/photos/{await _photo(site, flat)}"
    repo = AgencyRepository(db_session)
    agency_id = (await repo.open("Dom", "olga")).agency_id
    anna, ben = (
        await repo.add(agency_id, "anna", "agent"),
        await repo.add(agency_id, "ben", "agent"),
    )
    give = f"/agency/members/{anna.id}/hand-over"

    monkeypatch.setattr(get_settings(), "workspace_photos_max_mb", 0)
    refused = await site.as_("olga", "POST", give, json={"to": ben.id})
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "no_room")
    monkeypatch.undo()
    assert (await site.as_("olga", "POST", give, json={"to": ben.id})).status_code == 200

    await repo.remove(anna)
    await delete_account(db_session, site.people["anna"])
    assert (await site.as_("ben", "GET", path)).status_code == 200


async def test_listings_are_found_by_whether_they_have_photos(site):
    with_photo = await _flat(site, title="With")
    await _photo(site, with_photo)
    await _flat(site, title="Without")

    assert [f["title"] for f in await _listed(site, has_photos="true")] == ["With"]
    assert [f["title"] for f in await _listed(site, has_photos="false")] == ["Without"]


async def test_the_client_sees_the_photos_of_their_list_and_no_others(site):
    shown, hidden = await _flat(site, title="Shown"), await _flat(site, title="Hidden")
    photo, secret = await _photo(site, shown), await _photo(site, hidden)
    made = await site.as_(
        "anna", "POST", "/shortlists", json={"name": "Ewa", "property_ids": [shown]}
    )
    path = f"/shortlists/{made.json()['id']}/share"
    token = (await site.as_("anna", "POST", path)).json()["share_token"]

    seen = await site.as_(None, "GET", f"/shortlists/shared/{token}")
    [item] = seen.json()["items"]
    assert [p["id"] for p in item["photos"]] == [photo]
    assert shown not in seen.text, "the id of the listing is the agent's"
    shared = f"/shortlists/shared/{token}/photos"
    picture = await site.as_(None, "GET", f"{shared}/{photo}?size=large")
    assert (picture.status_code, picture.headers["content-type"]) == (200, "image/jpeg")
    assert (await site.as_(None, "GET", f"{shared}/{secret}")).status_code == 404
    assert (await site.as_(None, "GET", f"/shortlists/shared/x/photos/{photo}")).status_code == 404

    await site.as_("anna", "DELETE", path)
    assert (await site.as_(None, "GET", f"{shared}/{photo}")).status_code == 404


async def test_a_deleted_listing_takes_its_photos_along(site, db_session):
    flat = await _flat(site)
    photo = await _photo(site, flat)

    await site.as_("anna", "DELETE", f"/me/properties/{flat}")

    assert (
        await site.as_("anna", "GET", f"/me/properties/{flat}/photos/{photo}")
    ).status_code == 404
    assert await db_session.scalar(select(func.count(AgentPropertyPhoto.id))) == 0


async def test_an_account_takes_its_photos_out_and_away(site, db_session):
    flat = await _flat(site, "ben")
    photo = (await _add(site, flat, "ben")).json()["id"]

    exported = await export_account(db_session, site.people["ben"])

    [row] = exported["agent_property_photos"]
    assert (row["id"], row["property_id"], row["width"]) == (photo, flat, 800)
    assert "large" not in row and "small" not in row

    await delete_account(db_session, site.people["ben"])
    assert await db_session.scalar(select(func.count(AgentPropertyPhoto.id))) == 0


async def test_everything_goes_out_in_one_archive(site):
    first = await _flat(site, reference="A/1 ..", title="Dom")
    await _photo(site, first, data=_picture("red"))
    await _photo(site, first, kind="plan", data=_picture("white"))
    second = await _flat(site, title="Bez numeru")
    await _photo(site, second)
    await _flat(site, title="Bez zdjęć")

    response = await site.as_("anna", "GET", "/me/properties/export?format=zip")

    assert (response.status_code, response.headers["content-type"]) == (200, "application/zip")
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        assert sorted(archive.namelist()) == sorted(
            [
                "listings.xlsx",
                f"photos/a-1-{first[:8]}/01.jpg",
                f"photos/a-1-{first[:8]}/02-plan.jpg",
                f"photos/{second[:8]}/01.jpg",
            ]
        )
        inside = Image.open(io.BytesIO(archive.read(f"photos/a-1-{first[:8]}/01.jpg")))
        sheet = archive.read("listings.xlsx")
    assert inside.width == 800
    back = await site.as_(
        "ben",
        "POST",
        "/me/properties/import",
        files={"file": ("listings.xlsx", sheet)},
        data={"listing_type": "sale", "currency": "PLN"},
    )
    assert back.json()["imported"] == 3
