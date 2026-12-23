"""An agent's sheet is read as it was written: nothing invented, nothing lost in silence."""

import io
import zipfile
from datetime import UTC, date, datetime, timedelta

import pytest
from openpyxl import Workbook

from data import agent_sheet
from data.agent_sheet import SheetError, read_sheet

POLISH = (
    "Nr oferty;Tytuł;Miasto;Dzielnica;Ulica;Cena;Powierzchnia;Pokoje;Piętro;Rok budowy;Winda;Rodzaj;Telefon właściciela\n"
    "A-1;Jasne mieszkanie;Łódź;Śródmieście;Piotrkowska 1;549 000 zł;54,5 m2;3;2/4;1998;tak;mieszkanie;600 100 200\n"
    "A-2;;Kraków;;;1.250.000,00;80;4;parter;;nie;dom;\n"
)


def _facts(sheet, index=0):
    return {key: value for key, value in sheet.rows[index].facts.items() if value is not None}


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1250"])
def test_a_polish_sheet_is_understood(encoding):
    sheet = read_sheet("oferty.csv", POLISH.encode(encoding), "sale")

    assert sheet.errors == []
    assert _facts(sheet) == {
        "reference": "A-1",
        "title": "Jasne mieszkanie",
        "city": "Łódź",
        "district": "Śródmieście",
        "address": "Piotrkowska 1",
        "price": 549_000,
        "currency": "PLN",
        "area_sqm": 54.5,
        "rooms": 3,
        "floor": 2,
        "total_floors": 4,
        "year_built": 1998,
        "has_elevator": True,
        "property_type": "apartment",
        "listing_type": "sale",
    }


def test_what_the_sheet_does_not_say_stays_unsaid():
    facts = _facts(read_sheet("oferty.csv", POLISH.encode(), "rent"), 1)

    assert facts == {
        "reference": "A-2",
        "city": "Kraków",
        "price": 1_250_000,
        "area_sqm": 80,
        "rooms": 4,
        "floor": 0,
        "has_elevator": False,
        "property_type": "house",
        "listing_type": "rent",
    }


def test_the_columns_that_were_left_out_are_named():
    """The phone of a seller does not come in, and the agent is told so."""
    sheet = read_sheet("oferty.csv", POLISH.encode(), "sale")

    assert sheet.ignored_columns == ["Telefon właściciela"]
    assert "600" not in str(sheet.rows)


@pytest.mark.parametrize(
    "header, row",
    [
        ("City,Price,Area,Listing type", "Kraków,500000,50,for sale"),
        ("Город,Цена,Площадь,Сделка", "Kraków,500 000,50,продажа"),
        ("miasto,cena,metraż,transakcja", "Kraków,500000,50,sprzedaż"),
    ],
)
def test_three_languages_of_a_header(header, row):
    facts = _facts(read_sheet("a.csv", f"{header}\n{row}\n".encode(), "rent"))

    assert (facts["city"], facts["price"], facts["area_sqm"]) == ("Kraków", 500_000, 50)
    assert facts["listing_type"] == "sale"


def test_a_row_that_cannot_be_read_is_named_and_the_others_come_in():
    text = "miasto,cena,pokoje,rok\nKraków,500000,3,1990\n,400000,2,1990\nŁódź,do uzgodnienia,2,1990\n\nGdańsk,1,2,3990\n"

    sheet = read_sheet("a.csv", text.encode(), "sale")

    assert [row.facts["city"] for row in sheet.rows] == ["Kraków"]
    assert [(e.row, e.field, e.reason) for e in sheet.errors] == [
        (3, "city", "missing"),
        (4, "price", "unreadable"),
        (6, "year_built", "out_of_range"),
    ]


@pytest.mark.parametrize(
    "cell, price",
    [
        ("1 250 000,50", 1_250_000.5),
        ("1,250,000", 1_250_000),
        ("1.250.000", 1_250_000),
        ("1250.5", 1250.5),
        ("€ 1,250,000.50", 1_250_000.5),
        ("450.000", 450_000),
        ("450,000", 450_000),
        ("54,5", 54.5),
    ],
)
def test_a_number_is_read_the_way_it_is_written(cell, price):
    text = f"miasto;cena\nKraków;{cell}\n"

    assert _facts(read_sheet("a.csv", text.encode(), "sale"))["price"] == price


@pytest.mark.parametrize(
    "cell, floor, total",
    [("parter", 0, None), ("Parter / 4", 0, 4), ("3/10", 3, 10), ("-1", -1, None), ("2", 2, None)],
)
def test_a_floor_is_read_the_way_people_write_it(cell, floor, total):
    facts = _facts(read_sheet("a.csv", f"miasto;piętro\nKraków;{cell}\n".encode(), "sale"))

    assert (facts["floor"], facts.get("total_floors")) == (floor, total)


@pytest.mark.parametrize(
    "cell, balcony", [("tak", True), ("2", True), ("nie", False), ("0", False), ("zapytaj", None)]
)
def test_a_yes_or_no_is_not_guessed(cell, balcony):
    facts = _facts(read_sheet("a.csv", f"miasto;balkon\nKraków;{cell}\n".encode(), "sale"))

    assert facts.get("has_balcony") is balcony


@pytest.mark.parametrize(
    "header, row",
    [
        (
            "Miasto;Czynsz administracyjny;Klasa energetyczna;Dokładność lokalizacji;Data potwierdzenia",
        )
        + ("Kraków;650 zł;klasa B;ulica;21.12.2026",),
        ("City;Monthly costs;Energy class;Location precision;Confirmed on",)
        + ("Kraków;650;b;street;2026-12-21",),
        ("Город;Коммунальные платежи;Класс энергоэффективности;Точность адреса;Дата подтверждения",)
        + ("Kraków;650,00;B;улица;21-12-2026",),
    ],
)
def test_what_a_buyer_asks_next_is_read_too(header, row):
    sheet = read_sheet("a.csv", f"{header}\n{row}\n".encode(), "sale")

    assert (sheet.errors, sheet.unclear, sheet.ignored_columns) == ([], [], [])
    facts = _facts(sheet)
    assert facts["monthly_costs"] == 650
    assert facts["energy_rating"] == "B"
    assert facts["location_precision"] == "street"
    assert facts["confirmed_on"] == "2026-12-21"


@pytest.mark.parametrize("header", ["czynsz najmu", "odstępne"])
def test_the_rent_itself_is_the_price(header):
    facts = _facts(
        read_sheet("a.csv", f"miasto;{header};czynsz\nKraków;3000;600\n".encode(), "rent")
    )

    assert (facts["price"], facts["monthly_costs"]) == (3000, 600)


def test_a_day_is_read_from_a_workbook():
    book = Workbook()
    book.active.append(["miasto", "potwierdzono"])
    book.active.append(["Kraków", datetime(2026, 12, 21, 9, 30)])
    book.active.append(["Łódź", date(2026, 12, 21)])
    file = io.BytesIO()
    book.save(file)

    sheet = read_sheet("a.xlsx", file.getvalue(), "sale")

    assert [row.facts["confirmed_on"] for row in sheet.rows] == ["2026-12-21", "2026-12-21"]


@pytest.mark.parametrize(
    "header, cell, field, reason",
    [
        ("balkon", "zapytaj", "has_balcony", "unreadable"),
        ("rodzaj", "zamek", "property_type", "unknown_kind"),
        ("klasa energetyczna", "w trakcie", "energy_rating", "unreadable"),
        ("dokładność lokalizacji", "mniej więcej", "location_precision", "unreadable"),
        ("potwierdzono", "wczoraj", "confirmed_on", "unreadable"),
        ("potwierdzono", "03/04/2026", "confirmed_on", "unreadable"),
        ("potwierdzono", "31.02.2026", "confirmed_on", "unreadable"),
        (
            "potwierdzono",
            (datetime.now(UTC) + timedelta(days=3)).strftime("%d.%m.%Y"),
            "confirmed_on",
            "out_of_range",
        ),
    ],
)
def test_a_cell_that_is_not_clear_is_named_and_does_not_stop_its_row(header, cell, field, reason):
    sheet = read_sheet("a.csv", f"miasto;{header}\nKraków;{cell}\n".encode(), "sale")

    assert sheet.errors == []
    assert [(e.row, e.field, e.reason) for e in sheet.unclear] == [(2, field, reason)]
    kept = {"property_type": "other"}.get(field)
    assert _facts(sheet).get(field) == kept


def test_a_date_is_no_floor_and_a_long_text_is_no_title():
    """A workbook turns 2/4 into the second of April. That is not the 46114th floor."""
    book = Workbook()
    book.active.append(["miasto", "piętro", "tytuł"])
    book.active.append(["Kraków", datetime(2026, 4, 2), None])
    book.active.append(["Kraków", None, "x" * 301])
    book.active.append(["Kraków", True, None])
    file = io.BytesIO()
    book.save(file)

    sheet = read_sheet("a.xlsx", file.getvalue(), "sale")

    assert [(e.row, e.field, e.reason) for e in sheet.errors] == [
        (2, "floor", "unreadable"),
        (3, "title", "too_long"),
        (4, "floor", "unreadable"),
    ]


def test_the_agent_answers_for_the_currency_only_where_the_sheet_is_silent():
    def currencies(header: str, cell: str) -> list[str]:
        text = f"miasto;{header}\nKraków;{cell}\n"
        return [
            row.facts["currency"] for row in read_sheet("a.csv", text.encode(), "sale", "PLN").rows
        ]

    assert currencies("cena", "100") == ["PLN"]
    assert currencies("cena (EUR)", "100") == ["EUR"]
    assert currencies("cena", "100 $") == ["USD"]
    assert currencies("cena;waluta", "100;euro") == ["EUR"]


@pytest.mark.parametrize("cell", ["-5", "nan", "inf", "1e400", "=1+1", "12 or 15"])
def test_what_is_no_price_is_no_price(cell):
    sheet = read_sheet("a.csv", f"miasto;cena\nKraków;{cell}\n".encode(), "sale")

    assert not sheet.rows
    assert sheet.errors[0].field == "price"


def test_a_workbook_is_read_and_its_formulas_are_not_run():
    book = Workbook()
    sheet = book.active
    sheet.append(["Miasto", "Cena", "Pokoje", "Tytuł"])
    sheet.append(["Kraków", 500000, 3.0, '=HYPERLINK("https://example.com","x")'])
    file = io.BytesIO()
    book.save(file)

    facts = _facts(read_sheet("oferty.XLSX", file.getvalue(), "sale"))

    assert (facts["price"], facts["rooms"]) == (500_000, 3)
    assert "title" not in facts


def test_the_same_row_is_the_same_property_and_a_number_outweighs_the_words():
    first = read_sheet("a.csv", b"miasto;cena\nLublin;1000\nLublin;2000\n", "sale").rows
    again = read_sheet("b.csv", b"miasto;cena\nLublin;1000\n", "sale").rows
    assert again[0].source_key == first[0].source_key != first[1].source_key

    numbered = [
        read_sheet("a.csv", f"numer;miasto;cena\nA-1;Lublin;{price}\n".encode(), "sale").rows[0]
        for price in (1000, 2000)
    ]
    assert numbered[0].source_key == numbered[1].source_key


# --- Columns nobody knows by name ---------------------------------------------------

FOREIGN = "Ort;Kosten;qm;;Kosten 2\nKraków;500000;50;x;600\nŁódź;1 zł;40;;700\n"


def test_a_column_is_told_what_it_holds():
    sheet = read_sheet(
        "a.csv", FOREIGN.encode(), "sale", "PLN", mapping={0: "city", 1: "price", 2: "area_sqm"}
    )

    assert [(c.index, c.header, c.field) for c in sheet.columns] == [
        (0, "Ort", "city"),
        (1, "Kosten", "price"),
        (2, "qm", "area_sqm"),
        (3, "D", None),
        (4, "Kosten 2", None),
    ]
    assert sheet.columns[0].samples == ["Kraków", "Łódź"]
    assert [row.facts["price"] for row in sheet.rows] == [500_000, 1]
    assert sheet.ignored_columns == ["D", "Kosten 2"], "a column without a name goes by its letter"


def test_what_the_agent_says_of_a_column_outweighs_the_guess():
    text = "miasto;cena;cena ofertowa;tytuł\nKraków;1;2;x\n".encode()
    guessed = read_sheet("a.csv", text, "sale")
    assert guessed.rows[0].facts["price"] == 1
    assert guessed.ignored_columns == ["cena ofertowa"], "the first one is the guess"

    told = read_sheet("a.csv", text, "sale", mapping={2: "price", 3: None})

    assert told.rows[0].facts["price"] == 2
    assert "title" not in told.rows[0].facts
    assert told.ignored_columns == ["cena", "tytuł"]


@pytest.mark.parametrize("mapping", [{0: "city", 1: "city"}, {0: "colour"}, {500: "price"}])
def test_a_mapping_that_makes_no_sense_is_refused(mapping):
    with pytest.raises(SheetError) as refused:
        read_sheet("a.csv", FOREIGN.encode(), "sale", mapping=mapping)

    assert refused.value.reason == "mapping"


def test_a_preview_shows_the_columns_of_a_sheet_without_a_city():
    sheet = read_sheet("a.csv", FOREIGN.encode(), "sale", preview=True)

    assert [column.header for column in sheet.columns] == ["Ort", "Kosten", "qm", "D", "Kosten 2"]
    assert sheet.columns[1].samples == ["500000", "1 zł"]
    assert (sheet.rows, sheet.errors) == ([], []), "no row is blamed for a column nobody chose"


def test_a_sample_reads_like_the_cell():
    book = Workbook()
    book.active.append(["miasto", "pokoje", "dzień", "opis"])
    for _ in range(5):
        book.active.append(["Kraków", 3.0, datetime(2026, 4, 2), "x" * 200])
    file = io.BytesIO()
    book.save(file)

    columns = read_sheet("a.xlsx", file.getvalue(), "sale", preview=True).columns

    assert [column.samples for column in columns] == [["Kraków"], ["3"], ["2026-04-02"], ["x" * 80]]


def test_a_row_that_repeats_another_is_named_and_the_first_one_stays():
    text = "numer;miasto;cena\nA-1;Kraków;1\na-1;Kraków;2\n;Łódź;3\n;Łódź;3\n"

    sheet = read_sheet("a.csv", text.encode(), "sale")

    assert [row.facts["price"] for row in sheet.rows] == [1, 3]
    assert [(e.row, e.field, e.reason) for e in sheet.errors] == [
        (3, "reference", "repeated"),
        (5, "reference", "repeated"),
    ]


def test_what_the_agent_answers_for_the_sheet_is_told_from_what_the_sheet_says():
    text = "miasto;rodzaj;cena\nKraków;dom;1\nŁódź;;2 EUR\nLublin;zamek;\n"

    rows = read_sheet("a.csv", text.encode(), "rent", "PLN", property_type="studio").rows

    assert [row.facts["property_type"] for row in rows] == ["house", "studio", "other"]
    assert [sorted(row.assumed) for row in rows] == [
        ["currency", "listing_type"],
        ["listing_type", "property_type"],
        ["listing_type", "property_type"],
    ]
    other = read_sheet("a.csv", text.encode(), "sale", "EUR", property_type="loft").rows
    assert [row.source_key for row in other] == [row.source_key for row in rows]
    unanswered = read_sheet("a.csv", text.encode(), "sale").rows
    assert unanswered[1].facts["property_type"] == "other", "nobody said it is a flat"


@pytest.mark.parametrize(
    "name, data, reason",
    [
        ("a.pdf", b"%PDF", "format"),
        ("a.csv", b"", "empty"),
        ("a.csv", b"miasto;cena\n", "empty"),
        ("a.csv", b"foo;bar\n1;2\n", "no_city_column"),
        ("a.xlsx", b"not a workbook", "unreadable"),
        ("a.csv", b"\x00\x01\x02\x00", "unreadable"),
        ("a.csv", b"miasto\n\x81\x83\n", "unreadable"),
        ("a.csv", b'miasto\n"' + b"x" * 200_000 + b'"\n', "unreadable"),
        ("a.csv", b"miasto\n" + b"\n" * agent_sheet.MAX_ROWS * 10 + b"Lublin\n", "too_many_rows"),
        ("a.csv", b"x" * (agent_sheet.MAX_BYTES + 1), "too_large"),
    ],
    # The bytes themselves would be the name of the test, all twenty million of them.
    ids=lambda value: value if isinstance(value, str) else f"{len(value)} bytes",
)
def test_a_file_that_is_no_sheet_of_listings_is_refused_with_a_reason(name, data, reason):
    with pytest.raises(SheetError) as refused:
        read_sheet(name, data, "sale")

    assert refused.value.reason == reason


def test_a_sheet_has_a_size():
    rows = "miasto\n" + "Lublin\n" * (agent_sheet.MAX_ROWS + 1)

    with pytest.raises(SheetError) as refused:
        read_sheet("a.csv", rows.encode(), "sale")

    assert refused.value.reason == "too_many_rows"


def test_a_small_file_that_unpacks_into_a_huge_one_is_never_unpacked(monkeypatch):
    monkeypatch.setattr(agent_sheet, "MAX_UNPACKED_BYTES", 1000)
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/worksheets/sheet1.xml", "0" * 5000)

    with pytest.raises(SheetError) as refused:
        read_sheet("a.xlsx", file.getvalue(), "sale")

    assert refused.value.reason == "too_large"
