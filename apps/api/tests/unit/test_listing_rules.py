"""The rules of an agent's listings, one at a time and without the web around them."""

import io
import json
import zipfile
from typing import Any, Optional

import pytest
from fastapi import HTTPException, Response, UploadFile
from PIL import Image

from api.routers import agency, listing_photos, own_properties, shortlists
from config.settings import get_settings
from db.agency_repos import AgencyRepository
from db.models import User
from db.photo_repos import PhotoRepository
from db.repositories import UserRepository
from db.schemas.agency import HandOver
from db.schemas.workspace import (
    AgentPropertyCreate,
    AgentPropertyResponse,
    AgentPropertyUpdate,
    ListingQuery,
    PhotoOrder,
    ShortlistCreate,
)
from db.workspace_repos import AgentPropertyRepository
from services.account_data import export_account


class Desk:
    """One agent at work: every call is theirs."""

    def __init__(self, session: Any, agent: User):
        self.session, self.agent = session, agent
        self.me: dict[str, Any] = {"agent": agent, "session": session}

    async def add(self, **facts: Any) -> AgentPropertyResponse:
        whole = {"city": "Kraków", "property_type": "house", "listing_type": "sale", **facts}
        return await own_properties.create_own_property(AgentPropertyCreate(**whole), **self.me)

    async def change(self, listing: str, **facts: Any) -> AgentPropertyResponse:
        body = AgentPropertyUpdate(**facts)
        return await own_properties.update_own_property(listing, body, **self.me)

    async def find(self, **query: Any) -> list[Optional[str]]:
        found = await own_properties.list_own_properties(ListingQuery(**query), **self.me)
        return [listing.reference for listing in found.items]

    async def sheet(self, text: str | bytes, name: str = "a.csv", mapping: Any = None) -> Any:
        data = text.encode() if isinstance(text, str) else text
        return await own_properties.sent_sheet(
            file=UploadFile(io.BytesIO(data), filename=name),
            listing_type="rent",
            property_type=None,
            currency="PLN",
            mapping=mapping,
        )

    async def bring(self, *sheet: Any, update: bool = False, **more: Any) -> Any:
        sent = await self.sheet(*sheet, **more)
        return await own_properties.import_own_properties(sent, update=update, **self.me)

    async def export(self, form: Any) -> bytes:
        answer = await own_properties.export_own_properties(form, **self.me)
        if form != "zip":
            return bytes(answer.body)
        return b"".join([bytes(part) async for part in answer.body_iterator])  # type: ignore[attr-defined]

    async def photo(self, listing: str, kind: Any = "photo", data: Optional[bytes] = None) -> str:
        file = UploadFile(io.BytesIO(_picture() if data is None else data), filename="a.jpg")
        own = await listing_photos.own_property_id(listing, **self.me)
        added = await listing_photos.add_photo(file=file, kind=kind, property_id=own, **self.me)
        return added.id


def _picture() -> bytes:
    file = io.BytesIO()
    Image.new("RGB", (640, 480), "teal").save(file, "JPEG")
    return file.getvalue()


async def _refused(call: Any) -> str:
    with pytest.raises(HTTPException) as refusal:
        await call
    detail: Any = refusal.value.detail
    return str(detail["code"] if isinstance(detail, dict) else refusal.value.status_code)


@pytest.fixture
async def anna(db_session) -> Desk:
    return Desk(
        db_session, await UserRepository(db_session).create("anna@example.com", role="agent")
    )


@pytest.fixture
async def ben(db_session) -> Desk:
    return Desk(
        db_session, await UserRepository(db_session).create("ben@example.com", role="agent")
    )


async def test_a_number_is_one_listing(anna, monkeypatch):
    first, second = await anna.add(reference="A-1"), await anna.add(reference="A-2")

    assert await _refused(anna.add(reference="a-1")) == "reference_taken"
    assert await _refused(anna.change(second.id, reference="A-1")) == "reference_taken"
    assert (await anna.change(first.id, reference="a-1", price=5)).price == 5
    assert (await anna.change(first.id, reference=None)).reference is None
    assert (await anna.change(second.id, reference="A-1")).reference == "A-1"
    monkeypatch.setattr(own_properties, "MAX_PROPERTIES", 2)
    assert await _refused(anna.add()) == "account_full"


async def test_a_number_that_was_free_a_moment_ago(anna, monkeypatch):
    await anna.add(reference="A-1")
    other = await anna.add()

    async def saw_nothing_yet(self, key, than=None):
        return False

    monkeypatch.setattr(AgentPropertyRepository, "has_another", saw_nothing_yet)
    assert await _refused(anna.change(other.id, reference="A-1")) == "reference_taken"


async def test_a_deleted_listing_is_gone(anna, ben):
    listing = await anna.add(reference="A-1")

    assert await _refused(own_properties.delete_own_property(listing.id, **ben.me)) == "404"
    await own_properties.delete_own_property(listing.id, **anna.me)

    assert await anna.find() == []
    assert await _refused(own_properties.delete_own_property(listing.id, **anna.me)) == "404"


async def test_a_search_asks_for_what_is_stated(anna):
    await anna.add(reference="A", price=100, currency="PLN", rooms=2, area_sqm=40)
    await anna.add(reference="B", price=90, currency="EUR", energy_rating="B", city="Łódź")
    c = await anna.add(reference="C", property_type="loft", listing_type="rent")
    await anna.photo(c.id)

    for query, found in (
        ({"max_price": 100}, ["A"]),
        ({"min_price": 50, "currency": "EUR"}, ["B"]),
        ({"min_rooms": 1, "max_area": 50}, ["A"]),
        ({"energy_rating": "B"}, ["B"]),
        ({"city": "lodz"}, ["B"]),
        ({"property_type": "loft", "listing_type": "rent"}, ["C"]),
        ({"has_photos": True}, ["C"]),
        ({"has_photos": False}, ["B", "A"]),
    ):
        assert await anna.find(**query) == found, query


async def test_a_sheet_is_seen_first_and_changes_what_it_says(anna):
    listing = await anna.add(reference="A-1", price=1, title="Mine")
    text = "Kennung;Ort;Kosten\nA-1;Kraków;2\nB-1;Łódź;3\nB-1;Łódź;4\n;;5\n"
    mapping = json.dumps({"0": "reference", "1": "city", "2": "price"})
    sent = await anna.sheet(text, mapping=mapping)

    seen = await own_properties.preview_own_properties(sent, **anna.me)
    assert (seen.rows, seen.new, seen.known, seen.changed) == (2, 1, 1, 1)
    assert [(e.row, e.reason) for e in seen.errors] == [(4, "repeated"), (5, "missing")]

    kept = await anna.bring(text, mapping=mapping)
    assert (kept.imported, kept.updated, kept.already_there) == (1, 0, 1)
    changed = await anna.bring(text, mapping=mapping, update=True)
    assert (changed.imported, changed.updated, changed.already_there) == (0, 1, 1)
    [now] = (await own_properties.list_own_properties(ListingQuery(q="A-1"), **anna.me)).items
    assert (now.id, now.price, now.title) == (listing.id, 2, "Mine")
    for wrong in ("{", '{"0": "colour"}'):
        assert await _refused(anna.bring(text, mapping=wrong)) == "mapping"


async def test_everything_comes_back_from_its_file(anna, ben):
    first = await anna.add(reference="A-1", title="=1+1", has_garden=False)
    second = await anna.add()
    await anna.photo(first.id)
    await anna.photo(first.id, "plan")

    for form in ("csv", "xlsx"):
        same = await anna.bring(await anna.export(form), f"a.{form}", update=True)
        assert (same.imported, same.updated, same.already_there) == (0, 0, 2)
    with zipfile.ZipFile(io.BytesIO(await anna.export("zip"))) as archive:
        assert archive.namelist() == [
            "listings.xlsx",
            f"photos/a-1-{first.id}/01.jpg",
            f"photos/a-1-{first.id}/02-plan.jpg",
        ]
        brought = await ben.bring(archive.read("listings.xlsx"), "a.xlsx")
    assert brought.records.keys() == {first.id, second.id}
    assert await ben.find() == [None, "A-1"]


async def test_a_number_somebody_else_took_meanwhile_is_named(anna):
    one, two = await anna.add(reference="A-1"), await anna.add(reference="A-2")
    rows = (
        f"record key;number;city\n{one.id};A-2;Kraków\n{two.id};A-2;Kraków\n{one.id};B-1;Gdynia\n"
    )

    answer = await anna.bring(rows, update=True)

    assert [(e.row, e.reason) for e in answer.errors] == [(3, "repeated"), (2, "taken")]
    assert sorted(filter(None, await anna.find())) == ["A-1", "A-2", "B-1"]


async def test_the_photos_of_a_listing(anna, ben, monkeypatch):
    listing = await anna.add()
    one, two = await anna.photo(listing.id), await anna.photo(listing.id, "plan")
    own = {"property_id": listing.id, "session": anna.session}

    ordered = await listing_photos.arrange_photos(PhotoOrder(ids=[two, one]), **own)
    assert [(photo.id, photo.kind) for photo in ordered] == [(two, "plan"), (one, "photo")]
    assert await _refused(listing_photos.arrange_photos(PhotoOrder(ids=[one]), **own)) == "order"

    small = await listing_photos.get_photo(listing.id, one, "small", **anna.me)
    assert Image.open(io.BytesIO(bytes(small.body))).width == 480
    assert await _refused(listing_photos.get_photo(listing.id, one, "small", **ben.me)) == "404"
    assert await _refused(ben.photo(listing.id)) == "404"

    await listing_photos.delete_photo(one, **own)
    assert await _refused(listing_photos.delete_photo(one, **own)) == "404"
    told = await export_account(anna.session, anna.agent)
    assert [row["id"] for row in told["agent_property_photos"]] == [two]

    assert await _refused(anna.photo(listing.id, data=b"text")) == "not_a_photo"
    for name, value, code in (
        ("workspace_photos_total_max_mb", 0, "no_room_here"),
        ("workspace_photos_max_mb", 0, "no_room"),
    ):
        monkeypatch.setattr(get_settings(), name, value)
        assert await _refused(anna.photo(listing.id)) == code
    monkeypatch.setattr(listing_photos, "MAX_PHOTOS", 1)
    assert await _refused(anna.photo(listing.id)) == "too_many_photos"
    monkeypatch.setattr(listing_photos, "MAX_BYTES", 10)
    assert await _refused(anna.photo(listing.id)) == "photo_too_large"


async def test_a_client_sees_the_photos_of_their_list(anna):
    shown, hidden = await anna.add(), await anna.add()
    photo, secret = await anna.photo(shown.id), await anna.photo(hidden.id)
    made = await shortlists.create_shortlist(
        ShortlistCreate(name="Ewa", property_ids=[shown.id]), **anna.me
    )
    token = (await shortlists.share_shortlist(made.id, **anna.me)).share_token

    seen = await shortlists.get_shared_shortlist(token, Response(), session=anna.session)
    assert [p.id for p in seen.items[0].photos] == [photo]
    picture = await shortlists.get_shared_photo(token, photo, "large", session=anna.session)
    assert picture.media_type == "image/jpeg"
    call = shortlists.get_shared_photo(token, secret, "small", session=anna.session)
    assert await _refused(call) == "404"


async def test_listings_go_to_a_colleague_with_their_photos(db_session, anna, ben, monkeypatch):
    repo = AgencyRepository(db_session)
    owner = await repo.open("Dom", anna.agent.id)
    member = await repo.add(owner.agency_id, ben.agent.id, "agent")
    listing = await ben.add(reference="A-1")
    await ben.add(reference="S-1")
    await anna.add(reference="s-1")
    photo = await ben.photo(listing.id)
    colleague = await PhotoRepository(db_session).for_agent(
        anna.agent.id, listing.id, photo, "small"
    )
    assert colleague, "a colleague sees it before it is theirs"

    def give(giver: str, to: str, desk: Desk = anna) -> Any:
        return agency.hand_listings_over(giver, HandOver(to=to), **desk.me)

    assert await _refused(give(member.id, member.id)) == "same_member"
    assert await _refused(give(member.id, "nobody")) == "no_member"
    assert await _refused(give(member.id, owner.id, ben)) == "owner_only"
    monkeypatch.setattr(agency, "MAX_PROPERTIES", 1)
    assert await _refused(give(member.id, owner.id)) == "no_room"
    monkeypatch.undo()

    answer = await give(member.id, owner.id)

    assert (answer.moved, answer.stayed) == (1, 1)
    assert sorted(filter(None, await anna.find())) == ["A-1", "s-1"]
    assert await PhotoRepository(db_session).bytes_of(ben.agent.id) == 0
    member.role = "viewer"
    await db_session.flush()
    assert await _refused(give(owner.id, member.id)) == "viewer_receives_nothing"
