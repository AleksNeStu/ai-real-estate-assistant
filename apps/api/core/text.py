"""Text in the form two spellings of it are compared in."""

import unicodedata


def fold(text: str) -> str:
    """Lower-case text without diacritics: "Kraków" -> "krakow", "Łódź" -> "lodz"."""
    text = text.replace("ł", "l").replace("Ł", "L")
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()
