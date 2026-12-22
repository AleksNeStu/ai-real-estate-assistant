"""The demo catalogue has to look like a catalogue of homes (Task #35).

The catalogue used to be 250 rows of numbers that were drawn independently
of each other: a 192 m2 loft with one bathroom on the ninth floor of an
eight-floor building. The title, the address and the description never
reached the vector store either, so a visitor saw 250 cards that all said
"Untitled Property".
"""

import pytest
from sqlalchemy import select

from data.schemas import Property
from seeding.demo_data_generator import (
    CITY_PRICE_PER_SQM,
    CITY_RENT_PER_SQM,
    DISTRICT_STREETS,
    SQ_M_PER_ROOM,
    build_demo_listing,
    ordinal,
)
from vector_store.chroma_store import ChromaPropertyStore

LISTINGS = [build_demo_listing(i) for i in range(300)]


def test_every_listing_has_a_title_an_address_and_a_description():
    for listing in LISTINGS:
        assert listing["title"], "a listing without a title shows as Untitled Property"
        assert listing["address"], "a listing without an address shows no place"
        assert listing["description"], "a listing without a description shows no text"
        assert len(listing["title"]) > 5


def test_the_floor_is_a_floor_of_the_building():
    for listing in LISTINGS:
        assert listing["floor"] >= 1
        assert listing["floor"] <= listing["total_floors"]


def test_the_bathrooms_do_not_outnumber_the_rooms():
    for listing in LISTINGS:
        assert 1 <= listing["bathrooms"] <= listing["rooms"]


def test_the_area_follows_the_number_of_rooms():
    for listing in LISTINGS:
        low, high = SQ_M_PER_ROOM[listing["property_type"]]
        per_room = listing["area_sqm"] / listing["rooms"]
        assert low - 1 <= per_room <= high + 1, (
            f"{listing['property_type']} with {listing['rooms']} rooms and {listing['area_sqm']} m2"
        )


def test_the_price_follows_the_area():
    for listing in LISTINGS:
        city = listing["city"]
        if listing["listing_type"] == "sale":
            rate = CITY_PRICE_PER_SQM[city]
        else:
            rate = CITY_RENT_PER_SQM[city]
        actual = listing["price"] / listing["area_sqm"]
        assert rate * 0.8 <= actual <= rate * 1.25, (
            f"{listing['price']} PLN for {listing['area_sqm']} m2 in {city} "
            f"({actual:.0f} per m2, expected about {rate})"
        )


def test_the_amenities_follow_the_building():
    for listing in LISTINGS:
        if listing["total_floors"] < 4:
            assert not listing["has_elevator"]
        if listing["floor"] == 1:
            assert not listing["has_balcony"]
        if listing["property_type"] not in ("house", "townhouse"):
            assert not listing["has_garden"]


def test_the_description_names_the_listing():
    for listing in LISTINGS[:50]:
        assert listing["title"] in listing["description"]
        assert listing["city"] in listing["description"]


def test_the_street_belongs_to_the_district():
    """A listing in Zwierzyniec stands on a street of Zwierzyniec."""
    for listing in LISTINGS:
        streets = DISTRICT_STREETS[listing["city"]][listing["district"]]
        assert any(f"ul. {street} " in listing["address"] for street in streets), (
            f"{listing['address']} does not stand on a street of {listing['district']}"
        )


def test_the_floor_is_named_as_an_ordinal():
    """The description says "on the 3rd floor", not "on the 3 floor"."""
    for listing in LISTINGS:
        floor = listing["floor"]
        assert f"on the {ordinal(floor)} floor" in listing["description"], (
            f"the floor of {listing['id']} is not named as an ordinal"
        )


def test_the_description_does_not_repeat_itself():
    """ "fully furnished furniture" says the same thing twice."""
    for listing in LISTINGS:
        assert "furnished furniture" not in listing["description"]


def test_the_search_text_leads_with_the_title_and_the_address():
    listing = LISTINGS[0]
    prop = Property.model_validate(listing)
    text = prop.to_search_text()
    assert listing["title"] in text
    assert listing["address"] in text
    assert f"Property in {listing['city']}" in text


def test_the_vector_store_keeps_the_title_the_address_and_the_description():
    listing = LISTINGS[0]
    prop = Property.model_validate(listing)
    document = ChromaPropertyStore.property_to_document(None, prop)  # type: ignore[arg-type]

    assert document.metadata["title"] == listing["title"]
    assert document.metadata["address"] == listing["address"]
    assert document.metadata["description"] == listing["description"]
    assert document.metadata["floor"] == listing["floor"]
    assert document.metadata["total_floors"] == listing["total_floors"]


def test_a_listing_without_a_title_still_reaches_the_store():
    """A listing of another source may carry no title - it must not break."""
    prop = Property(
        id="prop-x",
        city="Krakow",
        price=1000,
        currency="PLN",
        property_type="apartment",
        listing_type="rent",
    )
    document = ChromaPropertyStore.property_to_document(None, prop)  # type: ignore[arg-type]

    assert "title" not in document.metadata
    assert "address" not in document.metadata
    assert document.page_content.startswith("Property in Krakow")


@pytest.mark.parametrize("index", [0, 1, 2])
def test_the_listing_validates(index):
    prop = Property.model_validate(build_demo_listing(index))
    assert prop.city
    assert prop.price and prop.price > 0


@pytest.mark.asyncio
async def test_the_seeded_accounts_carry_the_deployments_password(db_session, monkeypatch):
    """The seeded accounts are signable when the deployment says how.

    The accounts are named after the role they carry (demo.admin2@...),
    so they are worth signing into - and the password is the deployment's
    own, never the repository's.
    """
    from core.password import verify_password
    from db.models import User
    from seeding.demo_data_generator import ComprehensiveDemoDataGenerator

    monkeypatch.setenv("DEMO_USER_PASSWORD", "the-deployment-password")
    generator = ComprehensiveDemoDataGenerator(db_session)
    await generator._generate_users(4)

    users = (await db_session.execute(select(User))).scalars().all()
    assert len(users) == 4
    for user in users:
        assert user.role in ("user", "admin", "agent", "premium_user")
        assert user.hashed_password
        assert verify_password("the-deployment-password", user.hashed_password)


@pytest.mark.asyncio
async def test_the_seeded_accounts_carry_no_password_without_one(db_session, monkeypatch):
    """Without the deployment's password the accounts carry none at all."""
    from db.models import User
    from seeding.demo_data_generator import ComprehensiveDemoDataGenerator

    monkeypatch.delenv("DEMO_USER_PASSWORD", raising=False)
    generator = ComprehensiveDemoDataGenerator(db_session)
    await generator._generate_users(2)

    users = (await db_session.execute(select(User))).scalars().all()
    assert len(users) == 2
    for user in users:
        assert user.hashed_password is None


@pytest.mark.asyncio
async def test_the_seeded_agents_carry_their_listings(db_session):
    """An agent without listings reads zero in the directory.

    The agent directory's Listings column and the profile route's count both
    read the agent_listings table, so a seed that creates agents but no
    listings would show an empty column in the demo.
    """
    from db.models import AgentListing, AgentProfile, User
    from seeding.demo_data_generator import ComprehensiveDemoDataGenerator

    generator = ComprehensiveDemoDataGenerator(db_session)
    generator.agent_ids = ["agent-1", "agent-2", "agent-3"]
    generator.property_ids = [f"property-{i}" for i in range(20)]

    # A listing belongs to an agent, and an agent belongs to a user - so both
    # have to be real rows. The deployment enforces that, and a test that
    # writes a listing for an agent that was never created is writing a row
    # the database refuses.
    for i in range(len(generator.agent_ids)):
        db_session.add(User(id=f"user-{i}", email=f"user-{i}@example.com", is_active=True))
    await db_session.flush()
    for i, agent_id in enumerate(generator.agent_ids):
        db_session.add(AgentProfile(id=agent_id, user_id=f"user-{i}"))
    await db_session.flush()

    created = await generator._generate_agent_listings()

    listings = (await db_session.execute(select(AgentListing))).scalars().all()
    assert len(listings) == created
    assert created > 0
    for agent_id in generator.agent_ids:
        own = [listing for listing in listings if listing.agent_id == agent_id]
        assert own, f"{agent_id} has no listings"
        assert all(listing.is_active for listing in own)
        assert sum(1 for listing in own if listing.is_primary) == 1


async def _cleared(session):
    from unittest.mock import patch

    from seeding.demo_data_generator import ComprehensiveDemoDataGenerator

    generator = ComprehensiveDemoDataGenerator(session)
    with patch("seeding.demo_data_generator.ChromaPropertyStore"):
        await generator._clear_existing_data()
    return generator


@pytest.mark.asyncio
async def test_a_restart_keeps_what_real_visitors_left(db_session):
    """The demo starts again on every deploy; a request for a call must survive it."""
    from db.models import Lead, OAuthAccount, User, UserActivityEvent

    db_session.add_all(
        [
            User(id="demo-user-id", email="demo@example.com"),
            User(id="generated", email="demo.agent2@realestate.demo"),
            User(id="user-seed-001", email="alice@example.com"),
            User(id="real", email="buyer@example.org"),
        ]
    )
    await db_session.flush()
    db_session.add_all(
        [
            OAuthAccount(id="o1", user_id="generated", provider="google", provider_user_id="1"),
            OAuthAccount(id="o2", user_id="real", provider="google", provider_user_id="2"),
            Lead(id="l1", visitor_id="visitor-1", user_id="generated", email="lead.1@demo.com"),
            # An anonymous visitor writes through the shared demo account.
            Lead(id="l2", visitor_id="v-8c1", user_id="demo-user-id", email="buyer@example.org"),
            Lead(id="l3", visitor_id="v-9d2"),
            UserActivityEvent(
                id="e1",
                user_id_hash=1,
                session_id="demo-session-7",
                event_type="search",
                event_category="search",
            ),
            UserActivityEvent(
                id="e2",
                user_id_hash=2,
                session_id="a-real-session",
                event_type="search",
                event_category="search",
            ),
        ]
    )
    await db_session.commit()

    await _cleared(db_session)

    async def ids(model):
        return set((await db_session.execute(select(model.id))).scalars().all())

    # The sample account has a public password, so it goes with the generated ones.
    assert await ids(User) == {"demo-user-id", "real"}
    assert await ids(OAuthAccount) == {"o2"}
    assert await ids(Lead) == {"l2", "l3"}
    assert await ids(UserActivityEvent) == {"e2"}


@pytest.mark.asyncio
async def test_the_second_start_generates_the_same_accounts(db_session):
    """The shared account outlives the clear, so it is updated and not inserted twice."""
    from db.models import User

    for _ in range(2):
        generator = await _cleared(db_session)
        await generator._generate_users(6)

    emails = (await db_session.execute(select(User.email))).scalars().all()
    assert len(emails) == len(set(emails)) == 6
