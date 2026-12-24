"""The search reads the place, price, rooms, type and rent-or-sale from the text."""

import json
from pathlib import Path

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


@pytest.mark.parametrize(
    "city,said",
    [
        ("Warszawa", "w Warszawie"),
        ("Łódź", "w Łodzi"),
        ("Gdynia", "w Gdyni"),
        ("Sopot", "w Sopocie"),
        ("Białystok", "w Białymstoku"),
        ("Częstochowa", "w Częstochowie"),
        ("Katowice", "w Katowicach"),
        ("Kielce", "w Kielcach"),
        ("Zakopane", "w Zakopanem"),
        ("Opole", "w Opolu"),
        ("Toruń", "w Toruniu"),
        ("Bydgoszcz", "w Bydgoszczy"),
        ("Wrocław", "we Wrocławiu"),
        ("Gliwice", "w Gliwicach"),
        ("Zielona Góra", "w Zielonej Górze"),
        ("Bielsko-Biała", "w Bielsku-Białej"),
    ],
)
def test_a_city_is_found_the_way_a_sentence_says_it(city, said):
    query = f"mieszkanie {said} do 500 tys. zł"
    assert parse_search_query(query, [city, "Kraków"]).city == city
    # And it is named when the catalogue does not hold it.
    if city not in ("Zielona Góra", "Bielsko-Biała"):
        assert parse_search_query(query, ["Kraków"]).unmatched_location


@pytest.mark.parametrize(
    "query,city",
    [
        ("mieszkanie ul. Warszawska Kraków", "Kraków"),
        ("ul. Katowicka Wrocław", "Wrocław"),
        ("ul. Krakowska Warszawa", "Warszawa"),
        ("na Gdańskiej w Łodzi", "Łódź"),
        ("ulica Poznańska, Warszawa", "Warszawa"),
    ],
)
def test_a_street_named_after_a_city_is_not_the_city(query, city):
    catalogue = ["Kraków", "Warszawa", "Katowice", "Wrocław", "Gdańsk", "Łódź", "Poznań"]
    assert parse_search_query(query, catalogue).city == city


@pytest.mark.parametrize("query", ["dom w Milanówku", "do 200 000 francs", "german kitchen"])
def test_a_place_abroad_is_not_read_into_another_word(query):
    assert parse_search_query(query, CATALOGUE).unmatched_location is None


@pytest.mark.parametrize(
    "query", ["german kitchen", "opolskie okna", "radosny dom", "zielona kuchnia", "gorny taras"]
)
def test_a_word_that_only_begins_like_a_city_is_not_one(query):
    catalogue = ["Opole", "Zielona Góra", "Kraków"]
    parsed = parse_search_query(query, catalogue)
    assert (parsed.city, parsed.unmatched_location) == (None, None)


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
        ("mieszkanie do 700 tys. zł", None, 700_000),
        ("do 700 tysięcy złotych", None, 700_000),
        ("do 1,5 miliona", None, 1_500_000),
        ("квартира до 700 тыс. злотых", None, 700_000),
        ("от 300 тысяч до 1 млн", 300_000, 1_000_000),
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


@pytest.mark.parametrize("language", ["en", "pl", "ru"])
def test_the_question_of_the_front_page_is_read_the_same_in_every_language(language):
    messages = Path(__file__).parents[4] / "web" / "messages" / f"{language}.json"
    question = json.loads(messages.read_text(encoding="utf-8"))["landing"]["walkthrough"][
        "question"
    ]
    parsed = parse_search_query(question, CATALOGUE)
    assert (parsed.city, parsed.max_price) == ("Kraków", 700_000)
    assert (parsed.property_type, parsed.listing_type) == ("apartment", "sale")
