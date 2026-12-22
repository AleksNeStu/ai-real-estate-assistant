"""A fact the source does not state stays unknown, from the sheet to the price.

The import used to fill the gaps at random: a flat with no word about a garden
got one half of the time, and the comparative analysis then moved its price by
eight percent for it.
"""

import numpy as np
import pandas as pd
import pytest
from langchain_core.documents import Document

from analytics.cma_adjustments import CMAAdjustmentCalculator
from analytics.comparable_selector import ComparableSelector
from analytics.market_insights import MarketInsights
from api.routers.properties import _document_to_property
from data.csv_loader import DataLoaderCsv
from data.schemas import Property, PropertyCollection
from utils.exporters import ExportFormat, PropertyExporter
from vector_store.chroma_store.documents import DocumentMixin

FLAGS = [
    "has_parking",
    "has_garden",
    "has_pool",
    "has_garage",
    "has_bike_room",
    "is_furnished",
    "pets_allowed",
    "has_balcony",
    "has_elevator",
]
FACTS = [*FLAGS, "rooms", "bathrooms", "year_built", "energy_rating"]


def _sheet(**columns) -> pd.DataFrame:
    return pd.DataFrame(
        {"city": ["Kraków"], "price": [500000], "listing_type": ["sale"], **columns}
    )


def _imported(sheet: pd.DataFrame) -> list[Property]:
    return PropertyCollection.from_dataframe(DataLoaderCsv.format_df(sheet), source="s").properties


@pytest.mark.parametrize("attempt", range(3))
def test_a_sheet_without_a_column_states_nothing_about_it(attempt):
    (listing,) = _imported(_sheet())

    assert {fact: getattr(listing, fact) for fact in FACTS} == dict.fromkeys(FACTS)


def test_an_empty_cell_is_unknown_and_its_neighbour_is_kept():
    sheet = pd.DataFrame(
        {
            "city": ["A", "B"],
            "price": [100, 200],
            "rooms": [np.nan, 3],
            "bathrooms": [np.nan, 2],
            "has_garden": [None, "yes"],
            "year_built": [np.nan, 2010],
            "energy_rating": [None, "A"],
        }
    )

    by_city = {listing.city: listing for listing in _imported(sheet)}

    a, b = by_city["A"], by_city["B"]
    assert (a.rooms, a.bathrooms, a.has_garden, a.year_built, a.energy_rating) == (None,) * 5
    assert (b.rooms, b.bathrooms, b.has_garden, b.year_built, b.energy_rating) == (
        3,
        2,
        True,
        2010,
        "A",
    )


@pytest.mark.parametrize(
    ("cell", "expected"),
    [
        ("yes", True),
        ("No", False),
        ("TRUE", True),
        ("false", False),
        ("tak", True),
        ("nie", False),
        (1, True),
        (0, False),
        ("", None),
        ("?", None),
    ],
)
def test_a_written_answer_is_read_and_anything_else_is_unknown(cell, expected):
    (listing,) = _imported(_sheet(has_garage=[cell]))

    assert listing.has_garage is expected


@pytest.mark.parametrize("column", ["bathrooms", "has_bike_room", "bike_room"])
def test_a_bathroom_or_a_bike_room_is_not_the_number_of_rooms(column):
    (listing,) = _imported(_sheet(**{column: [1]}))

    assert listing.rooms is None


@pytest.mark.parametrize("column", ["rooms", "bedrooms", "Number of rooms", "room_count"])
def test_the_usual_names_for_rooms_are_still_read(column):
    (listing,) = _imported(_sheet(**{column: [3]}))

    assert listing.rooms == 3


def test_a_listing_without_a_price_is_kept():
    (listing,) = _imported(_sheet(title=["Flat"]).assign(price=[np.nan]))

    assert listing.price is None


def test_the_search_text_claims_no_amenities_only_when_that_is_known():
    unknown = Property(city="Kraków")
    without = Property(city="Kraków", **dict.fromkeys(FLAGS, False))

    assert "menities" not in unknown.to_search_text()
    assert "no special amenities" in without.to_search_text()


def test_the_index_record_holds_no_invented_fact():
    listing = Property(id="p1", city="Kraków", has_garden=False)

    metadata = DocumentMixin.__new__(DocumentMixin).property_to_document(listing).metadata

    assert metadata["has_garden"] is False
    assert not {"has_pool", "bathrooms", "rooms", "year_built", "energy_cert"} & set(metadata)


def test_an_unknown_amenity_does_not_move_the_price():
    subject = Property(city="Kraków", has_garden=True, has_pool=None)
    silent = Property(city="Kraków", has_garden=None, has_pool=True)
    without = Property(city="Kraków", has_garden=False, has_pool=None)
    calculator = CMAAdjustmentCalculator()

    assert calculator._adjust_amenities(subject, silent, 100_000) == []
    assert len(calculator._adjust_amenities(subject, without, 100_000)) == 1


def test_two_silent_listings_are_not_a_perfect_match():
    selector = ComparableSelector.__new__(ComparableSelector)
    silent = Property(city="Kraków")
    known = Property(city="Kraków", has_garden=True, has_pool=False)

    assert selector._score_amenities(silent, silent) == 5.0
    assert selector._score_amenities(known, known) == 10.0
    assert selector._score_amenities(known, silent) == 5.0


def _market(*gardens) -> MarketInsights:
    listings = [
        Property(id=str(i), city="Kraków", price=1000 + i, rooms=2, has_garden=garden)
        for i, garden in enumerate(gardens)
    ]
    return MarketInsights(PropertyCollection(properties=listings, total_count=len(listings)))


def test_a_share_counts_only_the_listings_that_answer():
    assert _market(True, False, None, None).get_overall_statistics().garden_percentage == 50
    assert _market(None, None).get_overall_statistics().garden_percentage is None


def test_a_city_names_only_the_amenities_somebody_answered():
    insights = _market(True, None).get_location_insights("Kraków")

    assert insights.amenity_availability == {"garden": 100.0}


def _exported(*listings: Property) -> str:
    collection = PropertyCollection(properties=list(listings), total_count=len(listings))
    return PropertyExporter(collection).export_to_markdown()


def test_an_export_names_the_gap_and_not_a_zero():
    text = _exported(
        Property(id="1", city="Kraków", price=500_000, currency="PLN", listing_type="sale"),
        Property(id="2", city="Kraków", has_parking=True, listing_type="rent"),
    )

    assert "**Price**: 500,000.00 PLN\n" in text, "a sale has no monthly price"
    assert "**Price**: not stated\n" in text
    assert "Bathrooms" not in text
    assert "**Properties with Parking**: 1 (100.0%)" in text
    assert "**Properties with Garden**: N/A" in text


def test_prices_in_two_currencies_have_no_average():
    text = _exported(
        Property(id="1", city="Kraków", price=3_000, currency="PLN", listing_type="rent"),
        Property(id="2", city="Berlin", price=1_000, currency="EUR", listing_type="rent"),
    )

    assert "**Average Price**: N/A (several currencies)" in text
    assert "**Kraków**: 1 properties (avg: 3,000.00 PLN)" in text
    assert "**Price**: 1,000.00 EUR per month" in text


@pytest.mark.parametrize("format", ["xlsx", "pdf", "csv", "json"])
def test_every_format_survives_listings_that_state_nothing(format):
    listings = [Property(id="1", city="Kraków"), Property(id="2", city="Kraków", has_garden=True)]
    collection = PropertyCollection(properties=listings, total_count=2)

    assert PropertyExporter(collection).export(ExportFormat(format))


def test_the_catalogue_says_unknown_where_the_listing_does():
    doc = Document(page_content="Flat", metadata={"id": "1", "has_parking": False})

    listing = _document_to_property(doc)

    assert listing["has_parking"] is False
    assert listing["has_garden"] is None


@pytest.mark.parametrize("flag", FLAGS)
def test_every_amenity_a_search_can_ask_for_is_in_the_index(flag):
    listing = Property(id="1", city="Kraków", **{flag: True})
    record = DocumentMixin.__new__(DocumentMixin).property_to_document(listing)

    assert record.metadata[flag] is True
    assert _document_to_property(record)[flag] is True
