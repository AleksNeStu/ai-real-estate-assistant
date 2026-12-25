"""The valuation on paper, in Polish or English.

The font goes into the file: without it a reader's computer picks one of its own, and
most of those have no "ł". Every deed the estimate stands on is in the table, and so is
every one that was left out, with the reason - the paper can be checked without us.
"""

import io
from datetime import date
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from db.schemas.deed_valuations import BrandResponse, DeedResponse, ValuationFigures

FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"
INK, QUIET, LINE = (
    colors.HexColor("#111318"),
    colors.HexColor("#5b6270"),
    colors.HexColor("#d5d8de"),
)

TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Analysis of registered sale prices",
        "flat": "{area} m² flat",
        "valued": "As of {day}",
        "county": "{county} county, {voivodeship}",
        "estimate": "Indicative price",
        "range": "Range",
        "per_sqm": "Per square metre",
        "too_few": "Not enough data",
        "too_few_text": "The register has {count} comparable sales. With fewer than {enough}"
        " there is no estimate: it would be a guess.",
        "how": "How it was computed",
        "how_text": "The estimate is the middle price per square metre of the {count} registered"
        " sales below, times {area} m². They are the ones most like this flat: up to 5 km away,"
        " up to 30% larger or smaller, sold in the two years before. The range runs from the"
        " tenth to the ninetieth percentile of the same sales. No model takes part.",
        "accuracy": "How accurate this is in the county",
        "accuracy_text": "We tried this on {tested} real sales of the last months as if they had not"
        " happened yet. Half of the estimates were within {error} of the price that was paid. In"
        " {inside} of 100 sales the price was inside the range.",
        "secondary": "Resale market only.",
        "primary": "Sales by developers only.",
        "any": "Resale and developer sales together.",
        "not_located": "The street was not found in the register, so the whole city was compared"
        " and no distances are given.",
        "deeds": "The sales it stands on",
        "left_out": "Left out by the agent",
        "day": "Date",
        "address": "Address",
        "distance": "Distance",
        "area": "Area",
        "price": "Price",
        "sqm": "Per m²",
        "deed": "Deed",
        "reason": "Reason",
        "source": "Source: Rejestr Cen Nieruchomości, the public register of prices from notarial"
        " deeds. Distances are in a straight line.",
        "notice": "This lists the prices that were paid. It is not an appraisal by a certified valuer"
        " (operat szacunkowy) and does not state the value of the property. It does not see the"
        " condition of the flat.",
        "page": "Page {page}",
    },
    "pl": {
        "title": "Analiza cen transakcyjnych",
        "flat": "Mieszkanie {area} m²",
        "valued": "Stan na {day}",
        "county": "powiat {county}, {voivodeship}",
        "estimate": "Orientacyjna cena",
        "range": "Przedział cen",
        "per_sqm": "Mediana za m²",
        "too_few": "Za mało danych",
        "too_few_text": "Liczba porównywalnych transakcji w rejestrze: {count}. Poniżej {enough} nie"
        " podajemy ceny, bo byłoby to zgadywanie.",
        "how": "Jak to policzono",
        "how_text": "Orientacyjna cena to mediana (środkowa wartość) cen za m² z transakcji"
        " wymienionych niżej (jest ich {count}), pomnożona przez {area} m². To"
        " transakcje najbardziej podobne do tego mieszkania: w promieniu 5 km, o"
        " powierzchni większej lub mniejszej najwyżej o 30%, z ostatnich dwóch lat."
        " Przedział obejmuje te same transakcje od 10. do 90. percentyla. Obliczeń"
        " nie wykonuje model językowy.",
        "accuracy": "Dokładność tej metody w tym powiecie",
        "accuracy_text": "Sprawdziliśmy tę metodę na {tested} prawdziwych transakcjach z ostatnich"
        " miesięcy, tak jakby jeszcze się nie odbyły. W połowie przypadków wynik"
        " różnił się od zapłaconej ceny o nie więcej niż {error}. W {inside} na 100"
        " transakcji cena mieściła się w przedziale.",
        "secondary": "Tylko rynek wtórny.",
        "primary": "Tylko sprzedaż od deweloperów.",
        "any": "Rynek wtórny i pierwotny razem.",
        "not_located": "Tej ulicy nie ma w rejestrze albo jej nie podano, więc porównano całą"
        " miejscowość, bez podawania odległości.",
        "deeds": "Transakcje, na których opiera się wynik",
        "left_out": "Pominięte przez agenta",
        "day": "Data",
        "address": "Adres",
        "distance": "Odległość",
        "area": "Pow.",
        "price": "Cena",
        "sqm": "Za m²",
        "deed": "Akt",
        "reason": "Powód",
        "source": "Źródło: Rejestr Cen Nieruchomości, publiczny rejestr cen z aktów"
        " notarialnych. Odległości podano w linii prostej.",
        "notice": "To zestawienie cen transakcyjnych. Nie jest operatem szacunkowym, nie"
        " określa wartości nieruchomości i nie zastępuje opinii rzeczoznawcy"
        " majątkowego. Nie uwzględnia stanu mieszkania.",
        "page": "Strona {page}",
    },
}


@lru_cache(maxsize=1)
def _load_fonts() -> None:
    for name in ("Regular", "Bold"):
        pdfmetrics.registerFont(TTFont(f"Noto-{name}", str(FONTS / f"NotoSans-{name}.ttf")))
    pdfmetrics.registerFontFamily("Noto", normal="Noto-Regular", bold="Noto-Bold")


def _style(size: float, color: Any = INK, bold: bool = False, **more: Any) -> ParagraphStyle:
    font = "Noto-Bold" if bold else "Noto-Regular"
    return ParagraphStyle(
        f"{size}{bold}", fontName=font, fontSize=size, leading=size * 1.4, textColor=color, **more
    )


class _Page:
    """How numbers and days are written in the language of the report."""

    def __init__(self, language: str):
        self.text = TEXTS[language]
        self.polish = language == "pl"

    def number(self, value: float, digits: int = 0) -> str:
        written = f"{value:,.{digits}f}"
        if digits:
            written = written.rstrip("0").rstrip(".")
        if self.polish:
            written = written.replace(",", "\u00a0").replace(".", ",")
        return written

    def money(self, value: float) -> str:
        amount = self.number(value)
        return f"{amount}\u00a0zł" if self.polish else f"PLN\u00a0{amount}"

    def percent(self, value: float) -> str:
        return f"{self.number(value * 100, 1)}%"

    def day(self, value: date) -> str:
        return f"{value:%d.%m.%Y}" if self.polish else f"{value.day} {value:%b %Y}"


def _address(figures: ValuationFigures) -> str:
    street = " ".join(filter(None, (figures.street, figures.number)))
    return ", ".join(filter(None, (street, figures.city)))


def _where(page: _Page, figures: ValuationFigures) -> str:
    """Which of the towns of this name it is."""
    if figures.county_name and figures.voivodeship:
        return page.text["county"].format(
            county=figures.county_name, voivodeship=figures.voivodeship
        )
    return figures.voivodeship or ""


def _letterhead(brand: BrandResponse, logo: Optional[bytes]) -> list[Flowable]:
    """Whose report it is. Without a word about that there is no head."""
    contacts = " · ".join(escape(line) for line in (brand.phone, brand.email) if line)
    lines = [
        Paragraph(escape(brand.company or brand.person or ""), _style(12, bold=True)),
        Paragraph(escape(brand.person or "") if brand.company else "", _style(9, QUIET)),
        Paragraph(contacts, _style(9, QUIET)),
    ]
    if not (brand.company or brand.person or contacts or logo):
        return []
    left: Any = ""
    if logo:
        picture = Image(io.BytesIO(logo))
        part = min(34 * mm / picture.imageWidth, 16 * mm / picture.imageHeight)
        picture.drawWidth, picture.drawHeight = (
            picture.imageWidth * part,
            picture.imageHeight * part,
        )
        picture.hAlign = "LEFT"
        left = picture
    widths = [38 * mm, 128 * mm] if logo else [166 * mm]
    head = Table([[left, lines]] if logo else [[lines]], colWidths=widths, hAlign="LEFT")
    head.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, LINE),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ]
        )
    )
    return [head, Spacer(1, 7 * mm)]


def _table(page: _Page, deeds: list[DeedResponse], with_reason: bool = False) -> Table:
    """The deeds. A long table goes on on the next page, under the same head."""
    text = page.text
    names = [
        "day",
        "address",
        "distance",
        "area",
        "price",
        "sqm",
        "reason" if with_reason else "deed",
    ]
    small, head = _style(7.5), _style(7.5, QUIET)
    rows = [[Paragraph(text[name], head) for name in names]]
    for deed in deeds:
        last = deed.left_out if with_reason else deed.reference
        cells = [
            page.day(deed.sold_on),
            deed.address,
            "–" if deed.distance is None else f"{page.number(deed.distance)} m",
            f"{page.number(deed.area_sqm, 1)} m²",
            page.money(deed.price),
            page.money(deed.price_per_sqm),
            last or "–",
        ]
        rows.append([Paragraph(escape(cell), small) for cell in cells])
    table = Table(
        rows, colWidths=[w * mm for w in (19, 41, 17, 16, 24, 21, 28)], repeatRows=1, hAlign="LEFT"
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
            ]
        )
    )
    return table


def _answer(page: _Page, figures: ValuationFigures) -> list[Flowable]:
    text = page.text
    if figures.estimate is None or figures.low is None or figures.high is None:
        said = text["too_few_text"].format(count=figures.used_count, enough=figures.enough)
        return [
            Paragraph(text["too_few"], _style(20, bold=True)),
            Spacer(1, 2 * mm),
            Paragraph(said, _style(10)),
        ]
    boxes = (
        (text["estimate"], page.money(figures.estimate), 20),
        (text["range"], f"{page.money(figures.low)} – {page.money(figures.high)}", 11),
        (text["per_sqm"], page.money(figures.price_per_sqm or 0), 11),
    )
    cells = [
        [Paragraph(name, _style(8.5, QUIET)), Paragraph(value, _style(size, bold=True))]
        for name, value, size in boxes
    ]
    answer = Table([cells], colWidths=[62 * mm, 68 * mm, 36 * mm], hAlign="LEFT")
    answer.setStyle(
        TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0)])
    )
    return [answer]


def valuation_pdf(
    figures: ValuationFigures,
    brand: BrandResponse,
    logo: Optional[bytes] = None,
    language: str = "pl",
) -> bytes:
    """The report as a file."""
    _load_fonts()
    page = _Page(language)
    text = page.text
    area = page.number(figures.area_sqm, 2)
    title, body, quiet = _style(11, bold=True), _style(9.5), _style(8, QUIET)

    story = _letterhead(brand, logo)
    story += [
        Paragraph(text["title"], _style(9, QUIET)),
        Paragraph(escape(_address(figures)), _style(17, bold=True)),
        Paragraph(escape(_where(page, figures)), _style(9, QUIET)),
        Paragraph(
            f"{text['flat'].format(area=area)} · "
            f"{text['valued'].format(day=page.day(figures.valued_on))}",
            _style(10),
        ),
        Spacer(1, 6 * mm),
        *_answer(page, figures),
        Spacer(1, 6 * mm),
    ]
    if figures.estimate is not None:
        notes = [text["how_text"].format(count=figures.used_count, area=area), text[figures.market]]
        if not figures.located:
            notes.append(text["not_located"])
        story += [Paragraph(text["how"], title), Paragraph(" ".join(notes), body)]
        if figures.accuracy:
            said = text["accuracy_text"].format(
                tested=page.number(figures.accuracy.tested),
                error=page.percent(figures.accuracy.median_error),
                inside=round(figures.accuracy.in_range * 100),
            )
            story += [Spacer(1, 4 * mm), Paragraph(text["accuracy"], title), Paragraph(said, body)]
        story.append(Spacer(1, 5 * mm))
    used = [deed for deed in figures.deeds if deed.used]
    if used:
        story += [Paragraph(text["deeds"], title), Spacer(1, 1.5 * mm), _table(page, used)]
    left_out = [deed for deed in figures.deeds if deed.left_out]
    if left_out:
        story += [
            Spacer(1, 6 * mm),
            Paragraph(text["left_out"], title),
            Spacer(1, 1.5 * mm),
            _table(page, left_out, with_reason=True),
        ]
    story += [
        Spacer(1, 6 * mm),
        KeepTogether([Paragraph(text["source"], quiet), Paragraph(text["notice"], quiet)]),
    ]

    def foot(canvas: Any, document: Any) -> None:
        canvas.setFont("Noto-Regular", 7.5)
        canvas.setFillColor(QUIET)
        canvas.drawRightString(A4[0] - 20 * mm, 11 * mm, text["page"].format(page=document.page))

    file = io.BytesIO()
    SimpleDocTemplate(
        file,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"{text['title']}: {_address(figures)}",
        author=brand.company or brand.person or "",
        lang=language,
    ).build(story, onFirstPage=foot, onLaterPages=foot)
    return file.getvalue()
