"""Text in the form two spellings of it are compared in."""

import re
import unicodedata

# A tab and a line break are text. The rest of them break a spreadsheet and a log.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean(text: str) -> str:
    """Text as it can be written anywhere: one kind of line break, nothing unprintable."""
    return _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n")).strip()


# What a spreadsheet would run instead of showing. A telephone number that starts
# with a plus is only a number.
_FORMULA = r"(?:[=@\t\r]|[+-](?![\d\s().-]*$))"
_GUARDED = re.compile(rf"'*{_FORMULA}")


def to_spreadsheet(text: str) -> str:
    """A cell of a table that opens as text. `from_spreadsheet` takes the sign off again."""
    return f"'{text}" if _GUARDED.match(text) else text


def from_spreadsheet(cell: str) -> str:
    return cell[1:] if cell.startswith("'") and _GUARDED.match(cell[1:]) else cell


def fold(text: str) -> str:
    """Lower-case text without diacritics: "Kraków" -> "krakow", "Łódź" -> "lodz"."""
    text = text.replace("ł", "l").replace("Ł", "L")
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()
