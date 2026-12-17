"""
Free-text parsing of the buyer's DECLARED facts.

A fact's content is the buyer's own words ("up to 500k", "Kraków"). The
parsers below are deliberately tolerant: they never raise on unexpected text
and a fact they cannot make sense of is ignored rather than guessed at.
"""

import re
import unicodedata
from typing import Any, Optional

# Currency words and symbols carry no amount - they only get in the way.
_CURRENCY_RE = re.compile(
    r"\b(zł|zlotych|zloty|zl|pln|eur|euro|usd|dollar|gbp|chf)\b|\$|€|£",
    re.IGNORECASE,
)

_CURRENCY_CODES = {
    "pln": "PLN",
    "zł": "PLN",
    "zl": "PLN",
    "zloty": "PLN",
    "zlotych": "PLN",
    "eur": "EUR",
    "euro": "EUR",
    "€": "EUR",
    "usd": "USD",
    "$": "USD",
    "gbp": "GBP",
    "£": "GBP",
    "chf": "CHF",
}

# "500 000" is one amount, not two. Only a group of exactly three digits is a
# thousands separator ("500 000"), a longer group is two separate numbers.
_DIGIT_GAP_RE = re.compile(r"(?<=\d)[\sÂ â€Ż](?=\d{3}(?!\d))")

# An amount and its scale: 500, 500k, 1.5m, 300 tys, 2 mln.
# The number may carry several separators ("1.500.000") - they are read as
# European thousands separators, never as decimal points.
_AMOUNT_RE = re.compile(
    r"(\d+(?:[.,]\d+)*)\s*(thousand|million|mln|mld|tyś|tys|ml|k|m)?",
    re.IGNORECASE,
)

_AMOUNT_SCALES = {
    "k": 1e3,
    "tys": 1e3,
    "tyś": 1e3,
    "thousand": 1e3,
    "m": 1e6,
    "ml": 1e6,
    "mln": 1e6,
    "mld": 1e6,
    "million": 1e6,
}

# A range connector between two amounts: "200k - 400k", "200k do 400k".
_RANGE_JOIN_RE = re.compile(r"[-–—~]")

# A budget phrase and the side it puts the amount on.
#
# The marker that comes LAST before the amount decides. A negation makes a
# "more than" a CEILING: "I don't want to spend more than 500k" is the exact
# opposite of "more than 500k", and reading it as a floor inverts the buyer's
# words. The negated forms are written out in full so that they win over the
# bare "more than" they contain.
_BUDGET_SIDE_MARKERS: tuple[tuple[re.Pattern[str], str], ...] = (
    # --- CEILINGS ---------------------------------------------------------
    # A negated "more than" - the buyer refuses to go above the amount.
    (
        re.compile(
            r"\b(?:do\s+not|don['’]?t|dont|never)\s+want\s+"
            r"(?:to\s+(?:spend|pay|go)\s+)?(?:more|over|above)(?:\s+than)?\b"
        ),
        "max",
    ),
    (re.compile(r"\bnot\s+more\s+than\b"), "max"),
    (re.compile(r"\bno\s+more\s+than\b"), "max"),
    (re.compile(r"\bless\s+than\b"), "max"),
    (re.compile(r"\bat\s+most\b"), "max"),
    (re.compile(r"\bup\s+to\b"), "max"),
    (re.compile(r"\bmaximum\b"), "max"),
    (re.compile(r"\bunder\b"), "max"),
    (re.compile(r"\bbelow\b"), "max"),
    (re.compile(r"\bmaksymalnie\b"), "max"),
    (re.compile(r"\bponizej\b"), "max"),
    (re.compile(r"\bno\s+more\b"), "max"),
    (re.compile(r"\bbudgetceiling\b"), "max"),
    # A plain budget with no keyword is a ceiling: "my budget is 500k".
    (re.compile(r"\bbudget\b"), "max"),
    (re.compile(r"\bbudzet\b"), "max"),
    # --- FLOORS -----------------------------------------------------------
    (re.compile(r"\bnot\s+less\s+than\b"), "min"),
    (re.compile(r"\bno\s+less\s+than\b"), "min"),
    (re.compile(r"\bat\s+least\b"), "min"),
    (re.compile(r"\bminimum\b"), "min"),
    (re.compile(r"\bstarting\s+from\b"), "min"),
    (re.compile(r"\bmore\s+than\b"), "min"),
    (re.compile(r"\bover\b"), "min"),
    (re.compile(r"\babove\b"), "min"),
    (re.compile(r"\bfrom\b"), "min"),
    (re.compile(r"\bco\s+najmniej\b"), "min"),
    (re.compile(r"\bpowyzej\b"), "min"),
    (re.compile(r"\bod\b"), "min"),
    (re.compile(r"\bbudgetfloor\b"), "min"),
)

# "no more than" / "not less than" carry a negation that would otherwise be
# read as the opposite keyword ("more than" inside "no more than").
_NEGATED_BUDGET_RE = re.compile(r"\b(?:no|not)\s+(more|less)\s+than\b")

# A ruled-out area may be written as a negation ("no Kraków"). The negation
# is not part of the place name, so it is stripped before the place is matched.
_RULE_OUT_NEGATIONS = frozenset(
    {"no", "not", "without", "avoid", "skip", "exclude", "nie", "bez", "omit"}
)


def _normalise_text(text: str) -> str:
    """Lowercase a text and drop its accents, so "Kraków" and "Krakow" match."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    without_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return without_marks.casefold()


def _token_sequence(text: str) -> list[str]:
    """Split a text into lowercase word tokens IN ORDER, accents dropped.

    A trailing plural "s" is dropped, so "apartments" and "apartment" are the
    same token. Both sides of every comparison go through this, so the
    comparison stays consistent.
    """
    tokens = re.findall(r"[a-z0-9]+", _normalise_text(text))
    return [t[:-1] if len(t) > 3 and t.endswith("s") else t for t in tokens]


def _text_tokens(text: str) -> set[str]:
    """The tokens of a text, as a set - order is not kept."""
    return set(_token_sequence(text))


def _place_name(value: Any) -> str:
    """The place name of a property field, without its trailing region."""
    return str(value or "").split(",")[0].strip()


def _place_sequence(content: str) -> tuple[str, ...]:
    """
    The words of a place the buyer named, in order.

    A leading negation ("no Kraków") is not part of the place name and is
    dropped - the buyer ruled the place out, whatever the phrasing.
    """
    tokens = _token_sequence(content)
    while tokens and tokens[0] in _RULE_OUT_NEGATIONS:
        tokens = tokens[1:]
    return tuple(tokens)


def _contains_sequence(tokens: list[str], sequence: tuple[str, ...]) -> bool:
    """Tell whether ``sequence`` appears in ``tokens`` as a contiguous run."""
    if not sequence or len(sequence) > len(tokens):
        return False
    first = sequence[0]
    for start in range(len(tokens) - len(sequence) + 1):
        if tokens[start] == first and tuple(tokens[start : start + len(sequence)]) == sequence:
            return True
    return False


def _scale_amount(number: str, suffix: Optional[str]) -> Optional[float]:
    """
    Read an amount out of a number written by a buyer.

    European thousands separators are understood: "1.500.000" is one million
    five hundred thousand, not one thousand five hundred. A separator that is
    followed by exactly three digits is a thousands separator; anything else
    is a decimal point. A number that cannot be read unambiguously (a date
    like "12.05.2024") is NOT guessed at - it returns None.

    Returns:
        The amount, or None when the number cannot be read.
    """
    parts = re.split(r"[.,]", number.strip())
    if len(parts) == 1:
        digits = parts[0]
    else:
        tails = parts[1:]
        if all(len(tail) == 3 and tail.isdigit() for tail in tails):
            # "1.500.000" and "500.000" - thousands separators.
            digits = "".join(parts)
        elif len(parts) == 2:
            # "500,50" and "500.50" - a decimal point.
            digits = parts[0] + "." + tails[0]
        else:
            # "12.05.2024" - a date, or anything else ambiguous.
            return None

    try:
        amount = float(digits)
    except ValueError:
        return None

    if suffix:
        amount *= _AMOUNT_SCALES.get(suffix.lower(), 1.0)
    return amount


def _is_range_fragment(fragment: str) -> bool:
    """Tell a range ("200k - 400k") from two separate amounts."""
    if "between" in fragment:
        return True
    if _RANGE_JOIN_RE.search(fragment):
        return True
    if re.search(
        r"\b(?:up\s+to|no\s+more\s+than|at\s+most|less\s+than|under|below"
        r"|more\s+than|over|above|minimum|maximum)\b",
        fragment,
    ):
        return False
    return bool(re.search(r"\b(?:to|and|or|od|do)\b", fragment))


def _currency_of(content: str) -> Optional[str]:
    """
    The currency a budget names, if it names one.

    Args:
        content: The buyer's own words ("up to 500k EUR").

    Returns:
        The currency code, or None when the content names none - in which
        case the catalogue's own currency is meant.
    """
    match = _CURRENCY_RE.search(content or "")
    if not match:
        return None
    return _CURRENCY_CODES.get(match.group(0).casefold())


def _currency_code(value: Any) -> Optional[str]:
    """
    The currency of a price, read the way a budget's currency is read.

    "PLN", "pln" and "zł" are the same currency. A row that states no
    currency - or an unknown one - returns None: the buyer's budget still
    applies to it, because a gap in the catalogue's data is not a reason to
    drop what the buyer said.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    code = _CURRENCY_CODES.get(text.casefold())
    if code is not None:
        return code
    upper = text.upper()
    if upper in set(_CURRENCY_CODES.values()):
        return upper
    return None


def _budget_side(text: str, position: int) -> str:
    """Tell whether the amount before ``position`` is a floor or a ceiling."""
    window = text[max(0, position - 80) : position]
    best_end = -1
    best_length = -1
    best_side = "max"

    for pattern, side in _BUDGET_SIDE_MARKERS:
        for match in pattern.finditer(window):
            end = match.end()
            length = len(match.group(0))
            # The marker that comes last wins; on a tie the longer one wins,
            # so "don't want to spend more than" beats the "more than" in it.
            if end > best_end or (end == best_end and length > best_length):
                best_end = end
                best_length = length
                best_side = side

    # A budget with no keyword is a ceiling: "my budget is 500k".
    return best_side


def _parse_budget(content: str) -> tuple[Optional[float], Optional[float]]:
    """
    Read a price range out of a free-text budget fact.

    Args:
        content: The fact in the buyer's own words ("up to 500k").

    Returns:
        (minimum, maximum). Either may be None. Never raises.
    """
    text = _normalise_text(content or "")
    if not text:
        return None, None

    text = _CURRENCY_RE.sub(" ", text)
    text = _DIGIT_GAP_RE.sub("", text)

    def _mask_negation(match: re.Match) -> str:
        return " budgetfloor " if match.group(1) == "less" else " budgetceiling "

    text = _NEGATED_BUDGET_RE.sub(_mask_negation, text)

    amounts: list[tuple[int, float]] = []
    for match in _AMOUNT_RE.finditer(text):
        amount = _scale_amount(match.group(1), match.group(2))
        if amount is None or amount < 1000:
            # Below a thousand this is not a price - it is a room count, a
            # year or a house number. Ignore it rather than guess.
            continue
        amounts.append((match.start(), amount))

    if not amounts:
        return None, None

    if len(amounts) >= 2 and amounts[0][1] <= amounts[1][1]:
        fragment = text[amounts[0][0] : amounts[1][0]]
        if _is_range_fragment(fragment):
            return amounts[0][1], amounts[1][1]

    minimum: Optional[float] = None
    maximum: Optional[float] = None
    for position, amount in amounts:
        if _budget_side(text, position) == "min":
            minimum = amount if minimum is None else max(minimum, amount)
        else:
            maximum = amount if maximum is None else min(maximum, amount)

    return minimum, maximum
