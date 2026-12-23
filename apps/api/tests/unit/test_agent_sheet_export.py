"""What goes out in a file comes back from it, to the last sign."""

import csv
import io
import json

import pytest
from openpyxl import load_workbook

from core.text import from_spreadsheet, to_spreadsheet
from data import agent_sheet
from data.agent_sheet import LIMITS, read_sheet
from data.agent_sheet_export import HEADERS, write_sheet

NASTY = '=HYPERLINK("x";"y")\n\'=1+1; "cytat", \'x\' _x0041_ \t+48 600 100 200\u2028żółć 🏠'
WHOLE = {
    "reference": "007",
    "title": "=1+1",
    "description": NASTY,
    "city": "Łódź",
    "district": "-5+A1",
    "address": "'=3 Maja 15",
    "property_type": "townhouse",
    "listing_type": "sublease",
    "price": 1250.125,
    "currency": "EUR",
    "area_sqm": 54.125,
    "rooms": 2.5,
    "floor": -1,
    "total_floors": 0,
    "year_built": 1998,
    "monthly_costs": 0.001,
    "energy_rating": "A+",
    "location_precision": "street",
    "confirmed_on": "2026-12-21",
    "has_elevator": True,
    "has_balcony": False,
    "has_garage": True,
    "has_parking": False,
    "has_garden": True,
    "is_furnished": False,
}
BARE = {"city": "Kraków", "property_type": "other", "listing_type": "sale", "price": 5.0}


def _listing(facts, id="0b0e9d3c-1"):
    return {**facts, "id": id}


@pytest.mark.parametrize("form", ["xlsx", "csv"])
def test_a_listing_comes_back_as_it_went(form):
    file = write_sheet([_listing(WHOLE, "one"), _listing(BARE, "two")], form)

    # Another answer in the form, and another currency: neither is asked.
    sheet = read_sheet(f"a.{form}", file, "rent", "PLN", property_type="loft")

    assert (sheet.errors, sheet.unclear, sheet.ignored_columns) == ([], [], [])
    assert [row.facts for row in sheet.rows] == [WHOLE, BARE]
    assert [row.record for row in sheet.rows] == ["one", "two"]
    assert not any(row.assumed for row in sheet.rows)


def test_every_fact_has_a_column_and_every_column_is_read():
    assert HEADERS.keys() == agent_sheet.FIELDS
    assert WHOLE.keys() == agent_sheet.FIELDS - {"record_key"}


@pytest.mark.parametrize("form", ["xlsx", "csv"])
@pytest.mark.parametrize("name", LIMITS)
def test_the_smallest_and_the_largest_number_come_back(name, form):
    low, high = LIMITS[name]
    odd = [] if name == "year_built" else [low + 0.125, high - 0.5, 1234.567]
    values = [v for v in (low, high, *odd) if low <= v <= high]
    listings = [_listing({**BARE, "reference": str(i), name: v}) for i, v in enumerate(values)]

    sheet = read_sheet(f"a.{form}", write_sheet(listings, form), "sale")

    assert [row.facts[name] for row in sheet.rows] == values


def test_a_workbook_of_listings_runs_nothing():
    [sheet] = load_workbook(io.BytesIO(write_sheet([_listing(WHOLE)], "xlsx"))).worksheets

    kinds = {cell.data_type for row in sheet.iter_rows() for cell in row}
    assert "f" not in kinds


def test_a_table_of_listings_opens_as_text_where_it_would_run():
    text = write_sheet([_listing(WHOLE)], "csv").decode("utf-8-sig")
    [_, row] = csv.reader(io.StringIO(text, newline=""), delimiter=";")

    assert not [cell for cell in row if cell[:1] in ("=", "@", "+")]
    assert "'=1+1" in row and "'-5+A1" in row
    assert "-1" in row, "a floor under the ground is a number"
    assert "54,125" in row, "and a number has the comma that goes with the semicolon"


@pytest.mark.parametrize(
    "text", ["=1", "'=1", "''=1", "'", "'x", "-5", "-5+A1", "+48 600", "@x", ""]
)
def test_the_guard_of_a_cell_is_taken_off_exactly(text):
    assert from_spreadsheet(to_spreadsheet(text)) == text


def test_a_full_account_fits_in_one_file_each_way():
    listings = [
        _listing(
            {**WHOLE, "reference": str(number), "description": ("Zażółć gęślą jaźń " * 300)[:4999]}
        )
        for number in range(agent_sheet.MAX_ROWS)
    ]

    for form in ("xlsx", "csv"):
        file = write_sheet(listings, form)
        assert len(file) < agent_sheet.MAX_BYTES
        assert len(read_sheet(f"a.{form}", file, "sale").rows) == agent_sheet.MAX_ROWS


def test_a_record_key_that_is_none_is_no_key():
    text = f"record key;city\nx y;Lublin\n{'g' * 64};Kraków\nabc-1;Łódź\n"

    sheet = read_sheet("a.csv", text.encode(), "sale")

    assert [(e.row, e.field) for e in sheet.unclear] == [(2, "record_key"), (3, "record_key")]
    assert [row.record for row in sheet.rows] == [None, None, "abc-1"]
    assert "record_key" not in json.dumps([row.facts for row in sheet.rows])
