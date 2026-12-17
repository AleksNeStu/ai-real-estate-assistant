"""What the catalogue endpoint reports.

The landing page states how many properties, in how many cities, with how many
agents. Those numbers have to come from the catalogue itself: a page that
hardcodes them starts lying the moment the seed changes. This test pins the
shape of the answer - the totals, the city breakdown and the order the cities
come in.
"""

from unittest.mock import patch

import pytest
from sqlalchemy import select

from api.routers import catalogue
from data.schemas import Property, PropertyCollection, PropertyType
from db.models import AgentProfile, User


def _property(city: str, price: float, currency: str = "PLN") -> Property:
    return Property(
        id=f"prop-{city}-{price}",
        city=city,
        rooms=2,
        bathrooms=1,
        price=price,
        area_sqm=50,
        has_parking=False,
        has_garden=False,
        property_type=PropertyType.APARTMENT,
        source_url="http://example.com/x",
        currency=currency,
    )


def _collection(*properties: Property) -> PropertyCollection:
    return PropertyCollection(
        properties=list(properties),
        total_count=len(properties),
        source="test",
    )


class TestCatalogueStats:
    """The live numbers of the catalogue."""

    async def test_reports_the_properties_the_cities_and_the_currencies(self, db_session):
        collection = _collection(
            _property("Kraków", 500000),
            _property("Kraków", 400000),
            _property("Warsaw", 300000, "EUR"),
        )

        with patch.object(catalogue, "load_collection", return_value=collection):
            stats = await catalogue.catalogue_stats(session=db_session)

        assert stats.total == 3
        assert [city.name for city in stats.cities] == ["Kraków", "Warsaw"]
        assert [city.count for city in stats.cities] == [2, 1]
        assert stats.currencies == ["EUR", "PLN"]

    async def test_the_cities_come_in_by_count_then_by_name(self, db_session):
        """Two cities with the same count are ordered by name, not by luck."""
        collection = _collection(
            _property("Wrocław", 400000),
            _property("Gdańsk", 400000),
            _property("Poznań", 500000),
        )

        with patch.object(catalogue, "load_collection", return_value=collection):
            stats = await catalogue.catalogue_stats(session=db_session)

        # Every city holds one property, so the count ties and the name
        # decides - the price does not enter into it.
        assert [city.name for city in stats.cities] == ["Gdańsk", "Poznań", "Wrocław"]
        assert [city.count for city in stats.cities] == [1, 1, 1]

    async def test_an_empty_catalogue_answers_with_zeros_not_an_error(self, db_session):
        """A deployment with no seed must still render the landing."""
        with patch.object(catalogue, "load_collection", return_value=None):
            stats = await catalogue.catalogue_stats(session=db_session)

        assert stats.total == 0
        assert stats.cities == []
        assert stats.currencies == []

    async def test_counts_the_agents_in_the_database(self, db_session):
        """The agent count is the live one, not a number from the seed file."""
        for index in range(2):
            user = User(email=f"agent-{index}@example.com", role="agent")
            db_session.add(user)
            await db_session.flush()
            db_session.add(AgentProfile(user_id=user.id, agency_name="Test Agency"))
        await db_session.commit()

        with patch.object(catalogue, "load_collection", return_value=_collection()):
            stats = await catalogue.catalogue_stats(session=db_session)

        assert stats.agents == 2

    async def test_the_currencies_are_the_listing_currencies(self, db_session):
        """A listing's own currency is reported, so the landing can say so."""
        collection = _collection(
            _property("Kraków", 500000, "PLN"),
            _property("London", 900000, "GBP"),
        )

        with patch.object(catalogue, "load_collection", return_value=collection):
            stats = await catalogue.catalogue_stats(session=db_session)

        assert stats.currencies == ["GBP", "PLN"]


class TestTheVectorStoreIsTheCatalogue:
    """The numbers come from the store the search answers with."""

    async def test_the_store_wins_over_the_cache_file(self, db_session):
        """A deployment that seeded its vector store reports the seeded numbers."""
        store = _FakeStore(
            total=2,
            metadatas=[
                {"city": "Kraków", "currency": "PLN"},
                {"city": "Kraków", "currency": "PLN"},
            ],
        )

        with patch.object(catalogue, "load_collection", return_value=_collection()):
            stats = await catalogue.catalogue_stats(session=db_session, store=store)

        assert stats.total == 2
        assert [city.name for city in stats.cities] == ["Kraków"]
        assert stats.currencies == ["PLN"]

    async def test_an_empty_store_falls_back_to_the_cache_file(self, db_session):
        """A deployment with a catalogue file and no store still reports numbers."""
        collection = _collection(_property("Warsaw", 300000))

        with patch.object(catalogue, "load_collection", return_value=collection):
            stats = await catalogue.catalogue_stats(session=db_session, store=_FakeStore())

        assert stats.total == 1
        assert [city.name for city in stats.cities] == ["Warsaw"]


class _FakeCollection:
    def __init__(self, total: int, metadatas: list[dict]) -> None:
        self._total = total
        self._metadatas = metadatas

    def count(self) -> int:
        return self._total

    def get(self, include=None, limit=None):
        return {"metadatas": self._metadatas}


class _FakeStore:
    """The shape of the vector store the endpoint reads."""

    def __init__(self, total: int = 0, metadatas: list[dict] | None = None) -> None:
        self.vector_store = _FakeVectorStore(_FakeCollection(total, metadatas or []))


class _FakeVectorStore:
    """The LangChain Chroma wrapper: the collection hangs under it."""

    def __init__(self, collection) -> None:
        self._collection = collection


@pytest.mark.parametrize("total", [0, 1, 7])
async def test_the_total_is_never_hardcoded(total, db_session):
    """Whatever the catalogue holds, the total is that number."""
    properties = tuple(_property(f"City{index}", 100000 * (index + 1)) for index in range(total))

    with patch.object(catalogue, "load_collection", return_value=_collection(*properties)):
        stats = await catalogue.catalogue_stats(session=db_session)

    assert stats.total == total


async def test_the_agent_count_is_read_from_the_table(db_session):
    """The count comes from the agents table, not from the property list."""
    rows = (await db_session.execute(select(AgentProfile))).scalars().all()
    assert len(rows) == 0

    with patch.object(catalogue, "load_collection", return_value=_collection()):
        stats = await catalogue.catalogue_stats(session=db_session)

    assert stats.agents == 0


class TestCityPrices:
    """Each city reports its sales and its rents apart, as medians."""

    async def test_sale_and_rent_are_never_mixed(self, db_session):
        from data.schemas import ListingType

        def listing(price: float, kind: ListingType, area: float = 50) -> Property:
            data = _property("Kraków", price).model_dump()
            data.update(
                id=f"{kind.value}-{price}", listing_type=kind, area_sqm=area, price_per_sqm=None
            )
            return Property(**data)

        collection = _collection(
            listing(400000, ListingType.SALE),
            listing(600000, ListingType.SALE, area=60),
            listing(900000, ListingType.SALE, area=100),
            listing(3000, ListingType.RENT),
            listing(5000, ListingType.RENT),
            listing(1200, ListingType.ROOM),
        )

        with patch.object(catalogue, "load_collection", return_value=collection):
            stats = await catalogue.catalogue_stats(session=db_session)

        city = stats.cities[0]
        assert city.count == 6
        assert city.currency == "PLN"
        assert city.sale is not None
        assert city.sale.count == 3
        assert city.sale.median_price == 600000
        assert city.sale.median_price_per_sqm == 9000
        assert city.sale.min_price == 400000
        assert city.sale.max_price == 900000
        # The room is neither a sale nor a flat's rent.
        assert city.rent is not None
        assert city.rent.count == 2
        assert city.rent.median_rent == 4000

    async def test_a_city_without_rentals_has_no_rent_block(self, db_session):
        from data.schemas import ListingType

        prop = _property("Gdańsk", 500000).model_copy(update={"listing_type": ListingType.SALE})
        with patch.object(catalogue, "load_collection", return_value=_collection(prop)):
            stats = await catalogue.catalogue_stats(session=db_session)

        assert stats.cities[0].rent is None
        assert stats.cities[0].sale is not None

    def test_one_currency_per_city(self):
        rows = [
            {"city": "Kraków", "price": 500000, "currency": "PLN", "listing_type": "sale"},
            {"city": "Kraków", "price": 700000, "currency": "PLN", "listing_type": "sale"},
            {"city": "Kraków", "price": 100000, "currency": "EUR", "listing_type": "sale"},
        ]
        city = catalogue.city_price_stats(rows)["Kraków"]
        assert city.currency == "PLN"
        assert city.sale is not None
        assert city.sale.count == 2
        assert city.sale.median_price == 600000

    def test_the_period_comes_from_the_listing_dates(self):
        rows = [
            {"city": "A", "price": 1, "listing_type": "sale", "scraped_at": "2026-01-02T10:00:00"},
            {"city": "A", "price": 2, "listing_type": "sale", "listed_at": "2025-06-01"},
            # A register row's load stamp is not a market date.
            {
                "city": "A",
                "price": 3,
                "listing_type": "sale",
                "source_platform": "rcn",
                "scraped_at": "2027-01-01T00:00:00",
            },
        ]
        period = catalogue.city_price_stats(rows)["A"].period
        assert str(period.from_) == "2025-06-01"
        assert str(period.to) == "2026-01-02"
        assert period.model_dump(by_alias=True) == {
            "from": period.from_,
            "to": period.to,
        }


class _SalesFakeCollection:
    def __init__(self, ids, metadatas):
        self._ids = ids
        self._metadatas = metadatas

    def get(self, include=None, limit=None):
        return {"ids": self._ids, "metadatas": self._metadatas}


class _SalesFakeStore:
    def __init__(self, collection):
        self.vector_store = type("VS", (), {"_collection": collection})()


class TestCatalogueCitySales:
    """The sale listings behind the city overview's price-range control."""

    async def test_returns_the_city_sales_cheapest_first_in_the_city_currency(self):
        collection = _SalesFakeCollection(
            ["a", "b", "c", "d", "e"],
            [
                {
                    "city": "Kraków",
                    "price": 700000,
                    "currency": "PLN",
                    "listing_type": "sale",
                    "lat": 50.06,
                    "lon": 19.95,
                },
                {
                    "city": "Kraków",
                    "price": 400000,
                    "currency": "PLN",
                    "listing_type": "sale",
                    "lat": 50.07,
                    "lon": 19.96,
                },
                {"city": "Kraków", "price": 3000, "currency": "PLN", "listing_type": "rent"},
                {"city": "Kraków", "price": 900000, "currency": "EUR", "listing_type": "sale"},
                {"city": "Warsaw", "price": 500000, "currency": "PLN", "listing_type": "sale"},
            ],
        )
        result = await catalogue.catalogue_city_sales("Kraków", store=_SalesFakeStore(collection))
        assert result.city == "Kraków"
        assert result.currency == "PLN"
        assert [listing.id for listing in result.listings] == ["b", "a"]
        assert [listing.price for listing in result.listings] == [400000, 700000]
        assert result.listings[0].lat == 50.07

    async def test_folds_polish_spelling_between_the_route_and_the_catalogue(self):
        collection = _SalesFakeCollection(
            ["x"],
            [{"city": "Łódź", "price": 450000, "currency": "PLN", "listing_type": "sale"}],
        )
        result = await catalogue.catalogue_city_sales("Lodz", store=_SalesFakeStore(collection))
        assert result.city == "Łódź"
        assert len(result.listings) == 1
        assert result.listings[0].price == 450000

    async def test_an_unknown_city_answers_an_empty_list(self):
        collection = _SalesFakeCollection(
            ["a"], [{"city": "Warsaw", "price": 1, "listing_type": "sale"}]
        )
        result = await catalogue.catalogue_city_sales("Lublin", store=_SalesFakeStore(collection))
        assert result.listings == []
        assert result.currency is None
