"""An agent's listings as a file the import reads back without a loss.

The words of the file are English whoever asks for it: the reader of a sheet knows
them, and so does the next program. `record key` tells which listing a row was, so
a number can be changed in the file.
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal
from typing import Any, Iterable, Mapping

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from core.text import clean, to_spreadsheet
from data.agent_sheet import THOUSANDS

HEADERS = {
    "reference": "Number",
    "title": "Title",
    "city": "City",
    "district": "District",
    "address": "Address",
    "location_precision": "Location precision",
    "property_type": "Property type",
    "listing_type": "Listing type",
    "price": "Price",
    "currency": "Currency",
    "monthly_costs": "Monthly costs",
    "area_sqm": "Area",
    "rooms": "Rooms",
    "floor": "Floor",
    "total_floors": "Total floors",
    "year_built": "Year built",
    "energy_rating": "Energy class",
    "has_elevator": "Elevator",
    "has_balcony": "Balcony",
    "has_garage": "Garage",
    "has_parking": "Parking",
    "has_garden": "Garden",
    "is_furnished": "Furnished",
    "confirmed_on": "Confirmed on",
    "description": "Description",
    "record_key": "Record key",
}


def _cell(value: Any) -> Any:
    """Text or a number. Yes and no are words: an empty cell is neither."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return clean(value) if isinstance(value, str) else value


def _rows(listings: Iterable[Mapping[str, Any]]) -> Iterable[list[Any]]:
    for listing in listings:
        facts = {**listing, "record_key": listing.get("id")}
        yield [_cell(facts.get(name)) for name in HEADERS]


def _number(name: str, value: int | float) -> str:
    """With the comma, which goes with the semicolon between the cells."""
    text = format(Decimal(repr(value)), "f")
    if name in THOUSANDS and len(text.partition(".")[2]) == 3:
        text += "0"  # `1250,125` would be read as a million and more
    return text.replace(".", ",")


def _table(listings: Iterable[Mapping[str, Any]]) -> bytes:
    text = io.StringIO(newline="")
    writer = csv.writer(text, delimiter=";")
    writer.writerow(HEADERS.values())
    for row in _rows(listings):
        writer.writerow(
            _number(name, value) if isinstance(value, (int, float)) else to_spreadsheet(value or "")
            for name, value in zip(HEADERS, row, strict=True)
        )
    # Without the mark a spreadsheet takes the letters for another alphabet.
    return text.getvalue().encode("utf-8-sig")


def _workbook(listings: Iterable[Mapping[str, Any]]) -> bytes:
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Listings")
    sheet.freeze_panes = "A2"
    sheet.append(list(HEADERS.values()))
    for row in _rows(listings):
        cells = [WriteOnlyCell(sheet, value=value) for value in row]
        for cell in cells:
            if isinstance(cell.value, str):
                cell.data_type = "s"  # a title that starts with `=` is a title
        sheet.append(cells)
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def write_sheet(listings: Iterable[Mapping[str, Any]], form: str) -> bytes:
    """The listings as `csv` or `xlsx`, with every fact that is stated."""
    return _table(listings) if form == "csv" else _workbook(listings)
