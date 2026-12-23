"""How much of the place of a listing somebody outside the office is told."""

import re
from typing import Any, Literal, Mapping, Optional

LocationPrecision = Literal["exact", "street", "district", "city"]

# The number of a house, with a flat: `5`, `5A`, `5-7`, `5/12`, `5 m. 12`.
_NUMBER = (
    r"\d+\s?[^\W\d]?"
    r"(?:\s?[/-]\s?\d+\s?[^\W\d]?)?"
    r"(?:\s?(?:m|lok|mieszkania|apt|flat|кв)\.?\s?\d+[^\W\d]?)?"
)
_WITH_NUMBER = re.compile(rf"(.*?\D)\s{_NUMBER}", re.IGNORECASE)
_NUMBER_SIGN = re.compile(r"\s(?:nr|no|№|дом|д)\.?$", re.IGNORECASE)
# A street that has a number in its name: `3 Maja`, `Al. 11 Listopada`.
_NAMED_AFTER_A_DAY = re.compile(
    r"(?:(?:ul|ulica|al|aleja|aleje|pl|plac|os|osiedle|rondo|skwer|ул|пл)\.?\s)?\d+\.?\s[^\d]+",
    re.IGNORECASE,
)


def _street(address: str) -> Optional[str]:
    """The street without the number of the house. Unsure which is which: nothing."""
    line = " ".join(address.partition(",")[0].split())
    numbered = _WITH_NUMBER.fullmatch(line)
    street = _NUMBER_SIGN.sub("", numbered[1]) if numbered else line
    has_number = any(sign.isdigit() for sign in street)
    if has_number and not (numbered and _NAMED_AFTER_A_DAY.fullmatch(street)):
        return None
    return street or None


def shown_place(facts: Mapping[str, Any]) -> dict[str, Optional[str]]:
    """The address and the district as the agent lets them be told.

    Without a word from the agent the street is not told: with it the reader can
    go around the agent.
    """
    precision = facts.get("location_precision") or "district"
    address = facts.get("address") or ""
    shown = {"exact": address or None, "street": _street(address)}
    return {
        "address": shown.get(precision),
        "district": None if precision == "city" else facts.get("district"),
    }
