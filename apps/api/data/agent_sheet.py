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
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from itertools import islice
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping, Optional

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from core.text import clean, fold, from_spreadsheet
from data.csv_loader import _read_answer

FORMATS = (".csv", ".xlsx")
MAX_BYTES = 20 * 1024 * 1024
MAX_UNPACKED_BYTES = 50 * 1024 * 1024
# As many as an account holds: what goes out in one file comes back in one.
MAX_ROWS = 2000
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
    "price": "price|asking price|cena|cena ofertowa|cena calkowita|czynsz najmu|odstepne|цена|стоимость",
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
    "monthly_costs": "monthly costs|monthly fees|service charge|czynsz|czynsz administracyjny|oplaty"
    "|oplaty miesieczne|коммунальные платежи|ежемесячные платежи",
    "energy_rating": "energy class|energy rating|epc|klasa energetyczna|энергокласс"
    "|класс энергоэффективности",
    "location_precision": "location precision|dokladnosc lokalizacji|точность адреса",
    # Which listing a row was when it went out (`data/agent_sheet_export.py`).
    "record_key": "record key",
    "confirmed_on": "confirmed on|last confirmed|data potwierdzenia|potwierdzono|дата подтверждения"
    "|подтверждено",
}
FIELDS = frozenset(_HEADERS)
_PROPERTY_TYPES = {
    "apartment": "apartment|flat|mieszkanie|apartament|квартира",
    "house": "house|dom|dom wolnostojacy|дом",
    "studio": "studio|kawalerka|студия",
    "townhouse": "townhouse|szeregowiec|szeregowka|blizniak|таунхаус",
    "loft": "loft|лофт",
    "other": "other|inne|inny|другое",
}
_LISTING_TYPES = {
    "sale": "sale|for sale|sell|sprzedaz|na sprzedaz|продажа",
    "rent": "rent|for rent|rental|lease|wynajem|najem|na wynajem|do wynajecia|аренда",
    "room": "room|pokoj|комната",
    "sublease": "sublease|podnajem|субаренда",
}
_PRECISIONS = {
    "exact": "exact|dokladna|dokladny adres|точный адрес",
    "street": "street|ulica|улица",
    "district": "district|dzielnica|район",
    "city": "city|miasto|miejscowosc|город",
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
LONGEST = {
    "reference": 100,
    "title": 300,
    "description": 5000,
    "address": 300,
    "city": 120,
    "district": 120,
}
LIMITS: dict[str, tuple[float, float]] = {
    "price": (0, 10_000_000_000),
    "monthly_costs": (0, 1_000_000),
    "area_sqm": (1, 1_000_000),
    "rooms": (0, 50),
    "floor": (-5, 200),
    "total_floors": (0, 200),
    "year_built": (1000, 2100),
}
# Where a single separator before three digits groups them.
THOUSANDS = ("price", "monthly_costs")
_SAMPLES = 3
_SHOWN = 80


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
    # The listing it was when it went out of an account, this one or another.
    record: Optional[str]
    facts: dict[str, Any]
    # The facts the sheet does not state itself: the agent answered for all of it.
    assumed: frozenset[str]

    @property
    def stated(self) -> dict[str, Any]:
        return {name: value for name, value in self.facts.items() if name not in self.assumed}


@dataclass
class SheetColumn:
    """A column as the sheet shows it, and the fact it holds, if anybody knows."""

    index: int
    header: str
    samples: list[str] = field(default_factory=list)
    field: Optional[str] = None


@dataclass
class Sheet:
    rows: list[SheetRow] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)
    # Cells that say something nobody can place. The row came in without them.
    unclear: list[RowError] = field(default_factory=list)
    columns: list[SheetColumn] = field(default_factory=list)

    @property
    def ignored_columns(self) -> list[str]:
        return [column.header for column in self.columns if column.field is None]


class _Unreadable(ValueError):
    """A cell that does not hold what its column promises. The text is the reason."""


class _Unclear(ValueError):
    """A cell the row can do without. What is kept of it, and the reason."""

    def __init__(self, reason: str, kept: Optional[str] = None):
        super().__init__(reason)
        self.reason, self.kept = reason, kept


def _plain(text: Any) -> str:
    """The words, without case, accents, signs and double spaces."""
    return " ".join(re.findall(r"[\w$€£₴²]+", fold(str(text)).replace("_", " ")))


def _words(table: dict[str, str]) -> dict[str, str]:
    return {_plain(word): name for name, words in table.items() for word in words.split("|")}


_FIELD_OF = _words(_HEADERS)
_PROPERTY_TYPE_OF = _words(_PROPERTY_TYPES)
_LISTING_TYPE_OF = _words(_LISTING_TYPES)
_CURRENCY_OF = _words(_CURRENCIES)
_PRECISION_OF = _words(_PRECISIONS)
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


def _within(name: str, *, thousands: bool = False) -> Callable[[Any], float]:
    low, high = LIMITS[name]

    def read(cell: Any) -> float:
        value = _number(cell, thousands=thousands)
        if not low <= value <= high:
            raise _Unreadable("out_of_range")
        return value

    return read


def _word_of(table: dict[str, str]) -> Callable[[Any], str]:
    def read(cell: Any) -> str:
        found = table.get(_plain(cell))
        if found is None:
            raise _Unreadable("unreadable")
        return found

    return read


def _kind(cell: Any) -> str:
    found = _PROPERTY_TYPE_OF.get(_plain(cell))
    if found is None:
        raise _Unclear("unknown_kind", "other")
    return found


def _energy_class(cell: Any) -> str:
    match = re.fullmatch(r"(?:\w+\s+)?(A\+|[A-G])", str(cell).strip().upper())
    if not match:
        raise _Unclear("unreadable")
    return match[1]


def _precision(cell: Any) -> str:
    found = _PRECISION_OF.get(_plain(cell))
    if found is None:
        raise _Unclear("unreadable")
    return found


def _record_key(cell: Any) -> str:
    if not re.fullmatch(r"[\w-]{1,36}", str(cell).strip()):
        raise _Unclear("unreadable")
    return str(cell).strip()


FIRST_DAY = date(2000, 1, 1)


def last_day() -> date:
    """Tomorrow: somewhere it is already."""
    return datetime.now(UTC).date() + timedelta(days=1)


def _day(cell: Any) -> str:
    """A day, written so that it cannot be another one. `03/04/2026` can."""
    if isinstance(cell, datetime):
        day = cell.date()
    elif isinstance(cell, date):
        day = cell
    else:
        text = str(cell).strip().replace("-", ".")
        year_first = re.match(r"\d{4}", text)
        try:
            day = datetime.strptime(text, "%Y.%m.%d" if year_first else "%d.%m.%Y").date()
        except ValueError:
            raise _Unclear("unreadable") from None
    if not FIRST_DAY <= day <= last_day():
        raise _Unclear("out_of_range")
    return day.isoformat()


def _written(cell: Any) -> str:
    """The text of a cell. A workbook keeps the number 17 as 17.0."""
    whole = isinstance(cell, float) and cell.is_integer()
    return clean(str(int(cell) if whole else cell))


def _text(name: str) -> Callable[[Any], str]:
    def read(cell: Any) -> str:
        text = _written(cell)
        if len(text) > LONGEST[name]:
            raise _Unreadable("too_long")
        return text

    return read


def _yes_or_no(cell: Any) -> bool:
    """Yes or no: `2` balconies are a balcony, "ask" is no answer."""
    answer = _read_answer(cell)
    if answer is None and str(cell).strip().isdigit():
        return True
    if answer is None:
        raise _Unclear("unreadable")
    return answer


_READ: dict[str, Callable[[Any], Any]] = {
    **{name: _text(name) for name in LONGEST},
    **{name: _within(name) for name in LIMITS},
    **{name: _within(name, thousands=True) for name in THOUSANDS},
    "year_built": lambda cell: int(_within("year_built")(cell)),
    "property_type": _kind,
    "listing_type": _word_of(_LISTING_TYPE_OF),
    "currency": _word_of(_CURRENCY_OF),
    "record_key": _record_key,
    "energy_rating": _energy_class,
    "location_precision": _precision,
    "confirmed_on": _day,
}


def _facts(cells: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    """What one row states, and the cells it did without.

    The first cell a row cannot do without, and that cannot be read, stops it.
    """
    facts: dict[str, Any] = {}
    unclear: list[tuple[str, str]] = []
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
        except _Unclear as exc:
            unclear.append((name, exc.reason))
            facts[name] = exc.kept
        except _Unreadable as exc:
            raise SheetCell(name, str(exc)) from None
    if not facts.get("city"):
        raise SheetCell("city", "missing")
    return {name: value for name, value in facts.items() if value is not None}, unclear


class SheetCell(ValueError):
    """The cell that stopped a row."""

    def __init__(self, name: str, reason: str):
        super().__init__(f"{name}: {reason}")
        self.name, self.reason = name, reason


def _hash(known: Any) -> str:
    return hashlib.sha256(json.dumps(known, sort_keys=True).encode()).hexdigest()


def number_key(reference: Optional[str]) -> Optional[str]:
    """What a listing with this number goes by, in capitals or not."""
    return _hash(["reference", reference.casefold()]) if reference else None


def source_key(facts: dict[str, Any], record: Optional[str] = None) -> str:
    """The same property has the same key, however often the sheet is sent."""
    return number_key(facts.get("reference")) or _hash(["record", record] if record else facts)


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
        for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter):
            yield map(from_spreadsheet, row)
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


def _columns(header: Mapping[int, Any], told: Mapping[int, Optional[str]]) -> list[SheetColumn]:
    """What each column holds: what the agent told, and a guess for the others."""
    fields = [name for name in told.values() if name]
    known = set(fields) <= _HEADERS.keys() and all(0 <= index < _MAX_COLUMNS for index in told)
    if not known or len(set(fields)) != len(fields):
        raise SheetError("mapping")
    taken = set(fields)
    columns = []
    for index in sorted({*header, *told}):
        cell = header.get(index)
        name = told.get(index)
        if index not in told:
            guess, _ = _header(cell)
            # Two columns for one fact: the first is the guess.
            name = guess if guess not in taken else None
            taken.add(name or "")
        shown = str(cell).strip()[:_SHOWN] if cell is not None else get_column_letter(index + 1)
        columns.append(SheetColumn(index, shown, field=name))
    return columns


def _sample(column: SheetColumn, cell: Any) -> None:
    shown = cell.date().isoformat() if isinstance(cell, datetime) else _written(cell)
    if len(column.samples) < _SAMPLES and shown[:_SHOWN] not in column.samples:
        column.samples.append(shown[:_SHOWN])


def _filled(row: Iterable[Any]) -> dict[int, Any]:
    cells = enumerate(islice(row, _MAX_COLUMNS))
    return {index: cell for index, cell in cells if cell is not None and str(cell).strip()}


def read_sheet(
    filename: str,
    data: bytes,
    listing_type: str,
    currency: Optional[str] = None,
    *,
    property_type: Optional[str] = None,
    mapping: Optional[Mapping[int, Optional[str]]] = None,
    preview: bool = False,
) -> Sheet:
    """Read the listings of a sheet.

    `listing_type`, `property_type` and `currency` are the agent's own answer for
    the rows that do not say it themselves, `mapping` for the columns nobody knows
    by their names. A preview of a sheet without a city shows its columns only.
    """
    suffix = Path(filename).suffix.lower()
    if suffix not in FORMATS:
        raise SheetError("format")
    if len(data) > MAX_BYTES:
        raise SheetError("too_large")

    sheet = Sheet()
    answers = {"listing_type": listing_type, "property_type": property_type or "other"}
    header: Optional[dict[int, Any]] = None
    columns: dict[int, SheetColumn] = {}
    header_currency: Optional[str] = None
    has_city = False
    keys: set[str] = set()
    read = 0
    rows = _csv_rows(data) if suffix == ".csv" else _workbook_rows(data)
    for number, row in enumerate(rows, start=1):
        if number > MAX_ROWS * 10:
            raise SheetError("too_many_rows")
        cells = _filled(row)
        if not cells:
            continue
        if header is None:
            header = cells
            columns = {column.index: column for column in _columns(header, mapping or {})}
            holds = {column.field: column.index for column in columns.values()}
            has_city = "city" in holds
            if not has_city and not preview:
                raise SheetError("no_city_column")
            _, header_currency = _header(header.get(holds.get("price", -1), ""))
            continue

        read += 1
        if read > MAX_ROWS:
            raise SheetError("too_many_rows")
        for index, cell in cells.items():
            if index not in columns:
                columns[index] = SheetColumn(index, get_column_letter(index + 1))
            _sample(columns[index], cell)
        if not has_city:
            continue
        named = {columns[index].field: cell for index, cell in cells.items()}
        try:
            facts, unclear = _facts({name: cell for name, cell in named.items() if name})
        except SheetCell as exc:
            sheet.errors.append(RowError(number, exc.name, exc.reason))
            continue
        if "price" in facts and header_currency:
            facts.setdefault("currency", header_currency)
        record = facts.pop("record_key", None)
        key = source_key(facts, record)
        if key in keys:
            sheet.errors.append(RowError(number, "reference", "repeated"))
            continue
        keys.add(key)
        sheet.unclear.extend(RowError(number, name, reason) for name, reason in unclear)
        # A row that was a listing here says all there is to say.
        if "price" in facts and currency and not record:
            answers["currency"] = currency
        else:
            answers.pop("currency", None)
        assumed = (answers.keys() - facts.keys()) | {name for name, _ in unclear}
        sheet.rows.append(
            SheetRow(
                row=number,
                source_key=key,
                record=record,
                facts={**answers, **facts},
                assumed=frozenset(assumed) - {"record_key"},
            )
        )

    if not read:
        raise SheetError("empty")
    sheet.columns = [columns[index] for index in sorted(columns)]
    return sheet
