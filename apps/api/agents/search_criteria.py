"""What a search query asks for, read on the server.

The search box sends free text. The server reads the place, the price, the
rooms, the property type and rent-or-sale out of it, applies what it read as
filters, and tells the page what it applied - so a search for "Berlin" in a
catalogue of Polish cities answers "not in the catalogue" instead of a list of
Warsaw flats that pretends to be an answer.

The place and the rooms reuse the query analyzer's patterns; the catalogue's
own city names are the vocabulary, matched without diacritics so "krakow"
finds "Kraków" and "warszawa" finds "Warsaw".
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import Iterable, Optional

from agents.query_analyzer import QueryAnalyzer
from core.text import fold

# Places a visitor names that are not in a Polish catalogue. A place on this
# list that the catalogue does hold is matched as a city first.
_KNOWN_PLACES = {
    fold(name): name
    for name in (
        # Europe
        "Berlin",
        "Munich",
        "Hamburg",
        "Frankfurt",
        "Cologne",
        "Vienna",
        "Prague",
        "Budapest",
        "Bratislava",
        "Paris",
        "Lyon",
        "Marseille",
        "Madrid",
        "Barcelona",
        "Valencia",
        "Malaga",
        "Seville",
        "Lisbon",
        "Porto",
        "Rome",
        "Milan",
        "Naples",
        "Florence",
        "Venice",
        "Turin",
        "London",
        "Manchester",
        "Edinburgh",
        "Dublin",
        "Amsterdam",
        "Rotterdam",
        "Brussels",
        "Antwerp",
        "Copenhagen",
        "Stockholm",
        "Oslo",
        "Helsinki",
        "Zurich",
        "Geneva",
        "Athens",
        "Istanbul",
        "Ankara",
        "Kyiv",
        "Kiev",
        "Lviv",
        "Vilnius",
        "Riga",
        "Tallinn",
        "Minsk",
        "Moscow",
        "Bucharest",
        "Sofia",
        "Belgrade",
        "Zagreb",
        "Ljubljana",
        "Dubai",
        "Tokyo",
        "Singapore",
        "New York",
        "Los Angeles",
        "Chicago",
        "Miami",
        "Toronto",
        # Countries
        "Germany",
        "France",
        "Spain",
        "Italy",
        "Portugal",
        "Austria",
        "Czechia",
        "Hungary",
        "Ukraine",
        "Lithuania",
        "Netherlands",
        "Belgium",
        "Sweden",
        "Norway",
        "Denmark",
        "Finland",
        "Greece",
        "Turkey",
        "England",
        "Ireland",
        "Switzerland",
        "USA",
        # Polish cities a catalogue may not hold
        "Warsaw",
        "Warszawa",
        "Kraków",
        "Gdańsk",
        "Gdynia",
        "Sopot",
        "Wrocław",
        "Poznań",
        "Łódź",
        "Lublin",
        "Katowice",
        "Szczecin",
        "Bydgoszcz",
        "Białystok",
        "Rzeszów",
        "Toruń",
        "Kielce",
        "Olsztyn",
        "Opole",
        "Zakopane",
        "Częstochowa",
        "Radom",
        "Gliwice",
        "Zabrze",
    )
}

_NUMBER = r"(\d{1,3}(?:[ \u00a0.,]\d{3})+|\d+(?:[.,]\d+)?)\s*(k|m|mln|mil+ion\w*|thousand|tys\w*|млн|миллион\w*|тыс\w*)?\b"
_MAX_WORDS = (
    r"under|below|up\s+to|less\s+than|max(?:imum)?|cheaper\s+than|do|poniżej|ponizej|до|не\s+дороже"
)
_MIN_WORDS = r"over|above|more\s+than|from|min(?:imum)?|at\s+least|od|powyżej|powyzej|от"
_RANGE = re.compile(
    rf"(?:between\s+|od\s+|от\s+|from\s+)?{_NUMBER}\s*(?:-|–|to|and|do|до)\s*{_NUMBER}",
    re.IGNORECASE,
)
_BOUND = re.compile(rf"\b({_MAX_WORDS}|{_MIN_WORDS})\s+{_NUMBER}", re.IGNORECASE)
_CURRENCY_AFTER = re.compile(r"^\s*(?:zł|zl|злот|pln|eur|€|usd|\$)", re.IGNORECASE)
_ROOM_AFTER = re.compile(r"^\s*-?\s*(?:bed|room|pok|комнат|odal)", re.IGNORECASE)
_MIN_WORD_SET = re.compile(rf"^(?:{_MIN_WORDS})$", re.IGNORECASE)

_RENT_WORDS = re.compile(
    r"\b(?:rent|rental|renting|to\s+let|lease|wynaj\w*|najem|аренд\w*|снять|сним\w*|kiral\w*)\b"
)
_SALE_WORDS = re.compile(
    r"\b(?:buy|buying|sale|purchase|sprzedaz\w*|sprzedam|kupi\w*|kupno|купить|покупк\w*|продаж\w*|продаю|satil\w*)\b"
)

_PROPERTY_TYPES: list[tuple[str, re.Pattern[str]]] = [
    ("studio", re.compile(r"\b(?:studio|studios|kawalerk\w*|студи\w*)\b")),
    ("loft", re.compile(r"\bloft\w*\b")),
    ("townhouse", re.compile(r"\b(?:townhouse\w*|szeregow\w*|таунхаус\w*)\b")),
    ("house", re.compile(r"\b(?:house|houses|dom|domy|domu|дом|дома)\b")),
    (
        "apartment",
        re.compile(r"\b(?:apartment\w*|flat|flats|condo\w*|mieszkan\w*|квартир\w*)\b"),
    ),
]


@dataclass
class ParsedSearch:
    """What the server read out of a search query and applied."""

    city: Optional[str] = None
    unmatched_location: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    rooms: Optional[float] = None
    property_type: Optional[str] = None
    listing_type: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)

    def as_filters(self) -> dict:
        """The fields that become search filters."""
        return {
            key: value
            for key, value in asdict(self).items()
            if key != "unmatched_location" and value is not None
        }


def _to_number(digits: str, suffix: Optional[str]) -> Optional[float]:
    raw = digits.replace(" ", " ").strip()
    if re.fullmatch(r"\d{1,3}(?:[ .,]\d{3})+", raw):
        value = float(re.sub(r"[ .,]", "", raw))
    else:
        try:
            value = float(raw.replace(",", "."))
        except ValueError:
            return None
    unit = (suffix or "").lower().rstrip(".")
    if unit == "k" or unit.startswith(("tys", "thousand", "тыс")):
        value *= 1_000
    elif unit.startswith(("m", "м")):
        value *= 1_000_000
    return value


def _is_price(value: Optional[float], after: str) -> bool:
    """A number is a price unless it is small or it counts rooms."""
    if value is None or value < 100:
        return False
    return not _ROOM_AFTER.match(after)


def _read_prices(query: str) -> tuple[Optional[float], Optional[float]]:
    for match in _RANGE.finditer(query):
        low = _to_number(match.group(1), match.group(2))
        high = _to_number(match.group(3), match.group(4))
        after = query[match.end() :]
        if (
            low is not None
            and high is not None
            and _is_price(high, after)
            and (low >= 100 or match.group(2))
        ):
            # "300-500k" means 300k to 500k.
            if match.group(4) and not match.group(2) and low < high / 100:
                low = _to_number(match.group(1), match.group(4))
            if low is not None and low <= high:
                return low, high

    min_price: Optional[float] = None
    max_price: Optional[float] = None
    for match in _BOUND.finditer(query):
        value = _to_number(match.group(2), match.group(3))
        if not _is_price(value, query[match.end() :]):
            continue
        word = re.sub(r"\s+", " ", match.group(1).lower())
        if _MIN_WORD_SET.match(word):
            min_price = min_price if min_price is not None else value
        else:
            max_price = max_price if max_price is not None else value

    if min_price is None and max_price is None:
        # A bare amount with a currency or a "k" reads as a ceiling.
        for match in re.finditer(_NUMBER, query, re.IGNORECASE):
            value = _to_number(match.group(1), match.group(2))
            after = query[match.end() :]
            if (match.group(2) or _CURRENCY_AFTER.match(after)) and _is_price(value, after):
                max_price = value
                break
    return min_price, max_price


def _city_vocabulary(known_cities: Iterable[str]) -> dict[str, str]:
    """Folded spelling -> the catalogue's own name for the city."""
    vocabulary: dict[str, str] = {}
    catalogue = {fold(city): city for city in known_cities if city}
    if not catalogue:
        # No catalogue to read the names from: the analyzer's own cities.
        catalogue = {fold(city): city for city in QueryAnalyzer.CITY_VARIANTS}
    vocabulary.update(catalogue)
    # The analyzer's aliases ("warszawa", "варшав") point at the catalogue's
    # spelling of the same city, whichever spelling the catalogue uses.
    for variants in QueryAnalyzer.CITY_VARIANTS.values():
        folded = [fold(v) for v in variants]
        target = next((catalogue[v] for v in folded if v in catalogue), None)
        if target is None:
            continue
        for variant in folded:
            vocabulary.setdefault(variant, target)
    return vocabulary


# What a sentence puts behind the stem of a name, folded: Polish, then Russian. An
# adjective is not among them: "ulica Warszawska" is a street, in any city.
_ENDINGS = (
    r"(?:a|e|i|o|u|y|ie|ia|iu|em|iem|om|ach|iach|ami|owi|ej"
    r"|а|е|и|у|ы|ю|я|ем|ои|ом)"
)

# The names whose stem itself changes in a sentence.
_IRREGULAR = {
    "bialystok": rf"bialy(?:|m|ego)stok{_ENDINGS}?",
    "gora": r"gor(?:a|y|e|ze)",
    "lodz": r"lodzi?a?",
    "opole": r"opol(?:e|u|a|em)",
    "sopot": rf"sopo(?:t{_ENDINGS}?|cie)",
}


@lru_cache(maxsize=4096)
def _in_a_sentence(name: str) -> re.Pattern[str]:
    """A folded name in the forms a sentence has it in.

    Polish and Russian bend a name: Warszawa, but "w Warszawie"; Katowice, but
    "w Katowicach". The last vowel gives way to an ending, a consonant stays.
    """
    words = re.split(r"([ -])", name)
    shortest = 6 if len(words) == 1 else 5

    def forms(word: str) -> str:
        if word in _IRREGULAR:
            return _IRREGULAR[word]
        plain = re.escape(word)
        if len(word) < 5:
            return plain
        if len(word) >= shortest and word[-1] in "aeioy":
            # Gdynia, "w Gdyni": here the ending may be nothing at all.
            maybe = "?" if word.endswith("ia") else ""
            return rf"(?:{plain}|{re.escape(word[:-1])}{_ENDINGS}{maybe})"
        return rf"{plain}{_ENDINGS}?"

    return re.compile(rf"(?<!\w){''.join(forms(word) for word in words)}(?!\w)")


def _find_city(folded_query: str, vocabulary: dict[str, str]) -> Optional[str]:
    best: Optional[tuple[int, int, str]] = None
    for spelling, city in vocabulary.items():
        match = _in_a_sentence(spelling).search(folded_query)
        if match and (best is None or (match.start(), -len(spelling)) < best[:2]):
            best = (match.start(), -len(spelling), city)
    return best[2] if best else None


def _find_foreign_place(query: str, folded_query: str) -> Optional[str]:
    for place in sorted(_KNOWN_PLACES, key=len, reverse=True):
        match = _in_a_sentence(place).search(folded_query)
        if match:
            # As the visitor wrote it, unless the sentence has bent the name.
            written = query[match.start() : match.end()]
            return written.title() if match.group() == place else _KNOWN_PLACES[place]
    return None


# The smallest budget read as a purchase price rather than a monthly rent.
PURCHASE_BUDGET_FLOOR = 50_000.0


def parse_search_query(query: str, known_cities: Iterable[str]) -> ParsedSearch:
    """Read the place, price, rooms, property type and rent-or-sale out of a query."""
    parsed = ParsedSearch()
    if not query or not query.strip():
        return parsed

    folded = fold(query)

    city = _find_city(folded, _city_vocabulary(known_cities))
    if city:
        parsed.city = city
    else:
        parsed.unmatched_location = _find_foreign_place(query, folded)

    parsed.min_price, parsed.max_price = _read_prices(folded)

    rooms = QueryAnalyzer.ROOMS_PATTERN.search(query)
    if rooms:
        parsed.rooms = float(rooms.group(1))

    for name, pattern in _PROPERTY_TYPES:
        if pattern.search(folded):
            parsed.property_type = name
            break

    is_rent = bool(_RENT_WORDS.search(folded))
    is_sale = bool(_SALE_WORDS.search(folded))
    if is_rent != is_sale:
        parsed.listing_type = "rent" if is_rent else "sale"
    elif not is_rent and not is_sale:
        # A budget of this size is a purchase price, never a monthly rent: no
        # rent in the catalogue's currencies comes near it. Without this,
        # "under 500k" matched every rent (they are all under 500k) and the
        # visitor who asked for a flat to buy was shown flats to rent.
        budget = max(parsed.min_price or 0.0, parsed.max_price or 0.0)
        if budget >= PURCHASE_BUDGET_FLOOR:
            parsed.listing_type = "sale"

    return parsed
