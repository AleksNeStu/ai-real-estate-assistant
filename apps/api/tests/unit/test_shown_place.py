"""How much of an address a client is told. In doubt, nothing of it."""

import pytest

from data.shown_place import shown_place

FLAT = {"address": "ul. Długa 5/12", "district": "Podgórze", "city": "Kraków"}


@pytest.mark.parametrize(
    "precision, address, district",
    [
        (None, None, "Podgórze"),
        ("exact", "ul. Długa 5/12", "Podgórze"),
        ("street", "ul. Długa", "Podgórze"),
        ("district", None, "Podgórze"),
        ("city", None, None),
    ],
)
def test_the_agent_decides_how_much_is_told(precision, address, district):
    place = shown_place({**FLAT, "location_precision": precision})

    assert place == {"address": address, "district": district}


@pytest.mark.parametrize(
    "written, street",
    [
        ("Długa 5", "Długa"),
        ("Długa 5A", "Długa"),
        ("Długa 5 m. 12", "Długa"),
        ("Długa 5  lok. 3", "Długa"),
        ("Długa 5-7", "Długa"),
        ("Długa 5, 31-147 Kraków", "Długa"),
        ("Długa", "Długa"),
        ("Jana Pawła II 14", "Jana Pawła II"),
        ("3 Maja 15", "3 Maja"),
        ("Al. 11 Listopada 3", "Al. 11 Listopada"),
        ("ул. Ленина 5 кв. 7", "ул. Ленина"),
    ],
)
def test_a_street_is_told_without_its_number(written, street):
    assert shown_place({"address": written, "location_precision": "street"})["address"] == street


@pytest.mark.parametrize(
    "written",
    [
        "3 Maja",
        "Długa 5 klatka 2",
        "Długa 5 10",
        "12 Main Street",
        "5",
        "Długa 5, wejście 2 od podwórza",
    ]
    + ["Długa nr 5", "działka 114/3 obręb 7", "", None],
)
def test_a_number_that_cannot_be_told_from_the_name_hides_the_street(written):
    shown = shown_place({"address": written, "location_precision": "street"})["address"]

    assert not shown or not any(sign.isdigit() for sign in shown)
