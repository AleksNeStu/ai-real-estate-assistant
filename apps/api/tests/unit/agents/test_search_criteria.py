"""The search reads the place, price, rooms, type and rent-or-sale from the text."""

import pytest

from agents.search_criteria import parse_search_query
from core.text import fold

CATALOGUE = ["Kraków", "Warszawa", "Gdańsk"]


def test_fold_strips_diacritics():
    assert fold("Kraków") == "krakow"
    assert fold("Łódź") == "lodz"


@pytest.mark.parametrize(
    "query,city",
    [
        ("apartment krakow", "Kraków"),
        ("mieszkanie w Krakowie", "Kraków"),
        ("flat in Warsaw", "Warszawa"),
        ("warszawa 2 pokoje", "Warszawa"),
        ("квартира в Варшаве", "Warszawa"),
        ("GDANSK", "Gdańsk"),
    ],
)
def test_known_city_is_matched_to_the_catalogue_spelling(query, city):
    parsed = parse_search_query(query, CATALOGUE)
    assert parsed.city == city
    assert parsed.unmatched_location is None


@pytest.mark.parametrize("query,place", [("berlin", "Berlin"), ("house in Madrid", "Madrid")])
def test_place_outside_the_catalogue_is_unmatched(query, place):
    parsed = parse_search_query(query, CATALOGUE)
    assert parsed.city is None
    assert parsed.unmatched_location == place


def test_a_polish_city_the_catalogue_lacks_is_unmatched():
    parsed = parse_search_query("apartment lublin", CATALOGUE)
    assert parsed.unmatched_location == "Lublin"


def test_ordinary_words_are_not_places():
    parsed = parse_search_query("nice apartment with balcony in good condition", CATALOGUE)
    assert parsed.city is None
    assert parsed.unmatched_location is None


def test_empty_catalogue_falls_back_to_the_analyzer_cities():
    assert parse_search_query("apartment krakow", []).city == "Krakow"


@pytest.mark.parametrize(
    "query,low,high",
    [
        ("apartments under 500k", None, 500_000),
        ("do 500 000 zł", None, 500_000),
        ("od 400 000 do 600 000 zł", 400_000, 600_000),
        ("300k-500k", 300_000, 500_000),
        ("over 300000", 300_000, None),
        ("below 1.2 mln", None, 1_200_000),
        ("apartment 65 m2 3 rooms", None, None),
        ("under 5 km from the centre", None, None),
    ],
)
def test_prices(query, low, high):
    parsed = parse_search_query(query, CATALOGUE)
    assert parsed.min_price == low
    assert parsed.max_price == high


@pytest.mark.parametrize(
    "query,rooms",
    [("2-bedroom flat", 2), ("2 rooms", 2), ("3 pokoje", 3), ("3-pokojowe mieszkanie", 3)],
)
def test_rooms(query, rooms):
    assert parse_search_query(query, CATALOGUE).rooms == rooms


@pytest.mark.parametrize(
    "query,listing_type",
    [
        ("flat for rent", "rent"),
        ("mieszkanie na wynajem", "rent"),
        ("apartment for sale", "sale"),
        ("mieszkanie na sprzedaż", "sale"),
        ("buy a house", "sale"),
        ("apartment", None),
        ("buy or rent", None),
    ],
)
def test_listing_type(query, listing_type):
    assert parse_search_query(query, CATALOGUE).listing_type == listing_type


@pytest.mark.parametrize(
    "query,ptype",
    [("studio", "studio"), ("family house", "house"), ("mieszkanie", "apartment"), ("x", None)],
)
def test_property_type(query, ptype):
    assert parse_search_query(query, CATALOGUE).property_type == ptype


def test_a_purchase_budget_asks_for_sales_only():
    """'under 500k' is a price to buy, so rents (all under 500k) are not matched."""
    parsed = parse_search_query("2-bedroom apartment in Krakow under 500k", ["Kraków"])
    assert parsed.max_price == 500000
    assert parsed.listing_type == "sale"


def test_a_rent_sized_budget_stays_undecided():
    parsed = parse_search_query("flat in Krakow under 3000", ["Kraków"])
    assert parsed.listing_type is None


def test_an_explicit_rent_wins_over_the_budget_rule():
    parsed = parse_search_query("house for rent in Krakow under 500k", ["Kraków"])
    assert parsed.listing_type == "rent"
