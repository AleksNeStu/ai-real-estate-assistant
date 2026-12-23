"""An agent's own sheet of listings, read as it was written.

The loader of the catalogue (`data/csv_loader.py`) fills in what a sheet does not
say: a city, a currency, coordinates, "rent". That is fine for a demo catalogue
and wrong here, where the next reader is a client. So this one answers for every
row: it came in as written, or it is named together with the reason it did not.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Optional

from openpyxl import load_workbook

from data.csv_loader import _read_answer

FORMATS = (".csv", ".xlsx")
MAX_BYTES = 5 * 1024 * 1024
MAX_UNPACKED_BYTES = 50 * 1024 * 1024
MAX_ROWS = 500
_MAX_COLUMNS = 100

# A header in English, Polish or Russian, without its accents, units and signs.
_HEADERS = {
    "reference": "reference|ref|id|listing id|number|nr|nr oferty|numer|numer oferty|symbol|sygnatura"
    "|номер|номер объекта|артикул",
    "title": "title|name|headline|tytul|nazwa|tytul oferty|название|заголовок",
    "description": "description|opis|opis oferty|описание",
    "city": "city|town|location|miasto|miejscowosc|lokalizacja|город",
    "district": "district|neighborhood|neighbourhood|dzielnica|osiedle|район",
    "address": "address|street|adres|ulica|адрес|улица",
    "property_type": "property type|type|typ|rodzaj|typ nieruchomosci|rodzaj nieruchomosci|тип"
    "|тип недвижимости",
    "listing_type": "listing type|offer type|deal|deal type|transaction|transakcja|typ transakcji"
    "|rodzaj transakcji|typ oferty|rodzaj oferty|сделка|тип сделки",
    "price": "price|asking price|cena|cena ofertowa|cena calkowita|цена|стоимость",
    "currency": "currency|waluta|валюта",
    "area_sqm": "area|size|living area|sqm|m2|powierzchnia|powierzchnia uzytkowa|pow|metraz|площадь",
    "rooms": "rooms|number of rooms|pokoje|liczba pokoi|ilosc pokoi|комнаты|количество комнат",
    "floor": "floor|pietro|этаж",
    "total_floors": "total floors|floors|liczba pieter|ilosc pieter|этажность|этажей",
    "year_built": "year built|year|rok budowy|rok|год постройки|год",
    "has_elevator": "has elevator|elevator|lift|winda|лифт",
    "has_balcony": "has balcony|balcony|balkon|балкон",
    "has_garage": "has garage|garage|garaz|гараж",
    "has_parking": "has parking|parking|miejsce parkingowe|парковка",
    "has_garden": "has garden|garden|ogrod|ogrodek|сад",
    "is_furnished": "is furnished|furnished|umeblowane|meble|мебель",
}
_PROPERTY_TYPES = {
    "apartment": "apartment|flat|mieszkanie|apartament|квартира",
    "house": "house|dom|dom wolnostojacy|дом",
    "studio": "studio|kawalerka|студия",
    "townhouse": "townhouse|szeregowiec|szeregowka|blizniak|таунхаус",
    "loft": "loft|лофт",
}
_LISTING_TYPES = {
    "sale": "sale|for sale|sell|sprzedaz|na sprzedaz|продажа",
    "rent": "rent|for rent|rental|lease|wynajem|najem|na wynajem|do wynajecia|аренда",
    "room": "room|pokoj|комната",
}
_CURRENCIES = {
    "PLN": "pln|zl|zł|злотый",
    "EUR": "eur|euro|€",
    "USD": "usd|$",
    "GBP": "gbp|£",
    "CZK": "czk|kc|kč",
    "UAH": "uah|₴",
}
_GROUND_FLOOR = {"parter", "ground", "ground floor", "цоколь"}
_UNITS = {"m2", "m²", "sqm", "mkw", "кв", "м", "м2", "м²"}
_LONGEST = {"reference": 100, "title": 300, "description": 5000, "address": 300}


class SheetError(ValueError):
    """The file as a whole is no sheet of listings."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class RowError:
    """Why one row did not come in. The number is the one the sheet shows."""

    row: int
    field: str
    reason: str


@dataclass(frozen=True)
class SheetRow:
    row: int
    source_key: str
    facts: dict[str, Any]


@dataclass
class Sheet:
    rows: list[SheetRow] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)
    ignored_columns: list[str] = field(default_factory=list)


class _Unreadable(ValueError):
    """A cell that does not hold what its column promises. The text is the reason."""


def _plain(text: Any) -> str:
    """Lower case, without accents, signs and double spaces."""
    folded = str(text).casefold().replace("ł", "l")
    letters = "".join(
        c for c in unicodedata.normalize("NFD", folded) if not unicodedata.combining(c)
    )
    # NFD takes the Cyrillic short i apart as well; both sides of a comparison
    # come through here, so they still meet.
    return " ".join(re.findall(r"[\w$€£₴²]+", letters.replace("_", " ")))


def _words(table: dict[str, str]) -> dict[str, str]:
    return {_plain(word): name for name, words in table.items() for word in words.split("|")}


_FIELD_OF = _words(_HEADERS)
_PROPERTY_TYPE_OF = _words(_PROPERTY_TYPES)
_LISTING_TYPE_OF = _words(_LISTING_TYPES)
_CURRENCY_OF = _words(_CURRENCIES)
_PLAIN_UNITS = {_plain(unit) for unit in _UNITS}


def _header(cell: Any) -> tuple[Optional[str], Optional[str]]:
    """The field a column holds, and the currency its header names."""
    plain = _plain(cell)
    words = plain.split()
    currency = next((_CURRENCY_OF[w] for w in words if w in _CURRENCY_OF), None)
    bare = " ".join(w for w in words if w not in _CURRENCY_OF and w not in _PLAIN_UNITS)
    return _FIELD_OF.get(plain) or _FIELD_OF.get(bare), currency


def _number(cell: Any, *, thousands: bool = False) -> float:
    """A number the way people write it: `1 250 000,50 zł`, `1,250,000`, `54.5 m²`.

    One separator with three digits after it is ambiguous. In a price it groups
    thousands; anywhere else it is the decimal point.
    """
    if isinstance(cell, bool) or isinstance(cell, datetime):
        raise _Unreadable("unreadable")
    if isinstance(cell, (int, float)):
        return float(cell)
    text = re.sub(r"(?i)\b(m2|м2|mkw)\b", "", str(cell))
    match = re.fullmatch(r"[^\d\-=]*(-?\d[\d\s.,']*)[^\d]*", text)
    if not match:
        raise _Unreadable("unreadable")
    digits = re.sub(r"[\s']", "", match[1]).rstrip(".,")
    separators = re.findall(r"[.,]", digits)
    if separators:
        last = separators[-1]
        whole, _, rest = digits.rpartition(last)
        grouped = separators.count(last) > 1 or (
            thousands and len(set(separators)) == 1 and len(rest) == 3
        )
        whole = re.sub(r"[.,]", "", whole)
        digits = whole + rest if grouped else f"{whole}.{rest}"
    return float(digits)


def _within(low: float, high: float, **options: Any) -> Callable[[Any], float]:
    def read(cell: Any) -> float:
        value = _number(cell, **options)
        if not low <= value <= high:
            raise _Unreadable("out_of_range")
        return value

    return read


def _word_of(table: dict[str, str], otherwise: Optional[str] = None) -> Callable[[Any], str]:
    def read(cell: Any) -> str:
        found = table.get(_plain(cell), otherwise)
        if found is None:
            raise _Unreadable("unreadable")
        return found

    return read


def _text(name: str) -> Callable[[Any], str]:
    def read(cell: Any) -> str:
        # A workbook keeps the number 17 as 17.0.
        whole = isinstance(cell, float) and cell.is_integer()
        text = str(int(cell) if whole else cell).strip()
        if len(text) > _LONGEST.get(name, 120):
            raise _Unreadable("too_long")
        return text

    return read


def _yes_or_no(cell: Any) -> Optional[bool]:
    """Yes, no, or nothing: `2` balconies are a balcony, "ask" is no answer."""
    answer = _read_answer(cell)
    if answer is None and str(cell).strip().isdigit():
        return True
    return answer


_YEAR_LIMIT = datetime.now(UTC).year + 10
_READ: dict[str, Callable[[Any], Any]] = {
    **{name: _text(name) for name in ("reference", "title", "description", "city")},
    **{name: _text(name) for name in ("district", "address")},
    "property_type": _word_of(_PROPERTY_TYPE_OF, "other"),
    "listing_type": _word_of(_LISTING_TYPE_OF),
    "currency": _word_of(_CURRENCY_OF),
    "price": _within(0, 10_000_000_000, thousands=True),
    "area_sqm": _within(5, 1_000_000),
    "rooms": _within(0, 50),
    "floor": _within(-5, 200),
    "total_floors": _within(0, 200),
    "year_built": lambda cell: int(_within(1000, _YEAR_LIMIT)(cell)),
}


def _facts(cells: dict[str, Any]) -> dict[str, Any]:
    """What one row states. The first cell that cannot be read stops it."""
    facts: dict[str, Any] = {}
    for name, cell in cells.items():
        try:
            if name == "floor" and isinstance(cell, str):
                if _plain(cell) in _GROUND_FLOOR:
                    cell = 0
                elif re.fullmatch(r"\s*\S+\s*/\s*\d+\s*", cell):
                    cell, _, total = cell.partition("/")
                    facts.setdefault("total_floors", _READ["total_floors"](total))
                    if _plain(cell) in _GROUND_FLOOR:
                        cell = 0
            facts[name] = _READ.get(name, _yes_or_no)(cell)
            if name == "price" and isinstance(cell, str):
                named = (_CURRENCY_OF.get(word) for word in _plain(cell).split())
                facts.setdefault("currency", next((c for c in named if c), None))
        except _Unreadable as exc:
            raise SheetCell(name, str(exc)) from None
    if not facts.get("city"):
        raise SheetCell("city", "missing")
    return {name: value for name, value in facts.items() if value is not None}


class SheetCell(ValueError):
    """The cell that stopped a row."""

    def __init__(self, name: str, reason: str):
        super().__init__(f"{name}: {reason}")
        self.name, self.reason = name, reason


def _key(facts: dict[str, Any]) -> str:
    """The same property has the same key, however often the sheet is sent."""
    reference = facts.get("reference")
    known: Any = ["reference", reference.casefold()] if reference else facts
    return hashlib.sha256(json.dumps(known, sort_keys=True).encode()).hexdigest()


def _csv_rows(data: bytes) -> Iterator[Iterable[Any]]:
    if b"\x00" in data:
        raise SheetError("unreadable")
    for encoding in ("utf-8-sig", "cp1250"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SheetError("unreadable")
    header = next((line for line in text.splitlines() if line.strip()), "")
    delimiter = max(";,\t|", key=header.count)
    try:
        yield from csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    except csv.Error as exc:
        raise SheetError("unreadable") from exc


def _workbook_rows(data: bytes) -> Iterator[Iterable[Any]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise SheetError("too_large")
        # Only what a formula showed when the file was saved. Nothing is computed.
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
        try:
            yield from book.worksheets[0].iter_rows(max_col=_MAX_COLUMNS, values_only=True)
        finally:
            book.close()
    except SheetError:
        raise
    except Exception as exc:  # noqa: BLE001 - a broken file fails in many places
        raise SheetError("unreadable") from exc


def read_sheet(
    filename: str, data: bytes, listing_type: str, currency: Optional[str] = None
) -> Sheet:
    """Read the listings of a sheet.

    `listing_type` and `currency` are the agent's own answer for the rows that do
    not say it themselves.
    """
    suffix = Path(filename).suffix.lower()
    if suffix not in FORMATS:
        raise SheetError("format")
    if len(data) > MAX_BYTES:
        raise SheetError("too_large")

    sheet = Sheet()
    columns: dict[int, str] = {}
    header_currency: Optional[str] = None
    header_seen = False
    read = 0
    rows = _csv_rows(data) if suffix == ".csv" else _workbook_rows(data)
    for number, row in enumerate(rows, start=1):
        if number > MAX_ROWS * 10:
            raise SheetError("too_many_rows")
        cells = {i: c for i, c in enumerate(row) if c is not None and str(c).strip()}
        if not cells:
            continue
        if not header_seen:
            header_seen = True
            for index, cell in cells.items():
                name, named_currency = _header(cell)
                if name is None or name in columns.values():
                    sheet.ignored_columns.append(str(cell).strip()[:80])
                    continue
                columns[index] = name
                if name == "price":
                    header_currency = named_currency
            if "city" not in columns.values():
                raise SheetError("no_city_column")
            continue

        read += 1
        if read > MAX_ROWS:
            raise SheetError("too_many_rows")
        try:
            facts = _facts({columns[i]: cell for i, cell in cells.items() if i in columns})
        except SheetCell as exc:
            sheet.errors.append(RowError(number, exc.name, exc.reason))
            continue
        facts.setdefault("listing_type", listing_type)
        if "price" in facts and "currency" not in facts and (header_currency or currency):
            facts["currency"] = header_currency or currency
        sheet.rows.append(SheetRow(number, _key(facts), facts))

    if not read:
        raise SheetError("empty")
    return sheet
