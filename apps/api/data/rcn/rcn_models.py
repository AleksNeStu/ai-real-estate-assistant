"""The shape of one RCN transaction, and of the address it carries."""

import hashlib
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Optional


def normalize_text(value: Optional[str]) -> str:
    """Fold a place name into a comparable form.

    The register writes streets in capitals with Polish diacritics; a visitor
    writes them the way they say them. Comparing the two needs the same
    folding on both sides.
    """
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.upper().split())


@dataclass(frozen=True)
class RCNAddress:
    """A Polish address as the RCN spells it.

    The register stores it as one packed string:
    ``MSC:KRAKÓW;UL:RACIBORSKA;NR_PORZ:17`` — municipality, street, number.
    """

    city: str
    street: str
    number: str = ""

    def __str__(self) -> str:
        # A sale the register published without a street is named by the city
        # it belongs to, and nothing else - a street with nothing in front of
        # it would be a street the register never named.
        parts = [self.street] if self.street else []
        if self.number:
            parts.append(self.number)
        if not parts:
            return self.city
        return f"{', '.join(parts)}, {self.city}" if self.city else ", ".join(parts)


@dataclass(frozen=True)
class RCNTransaction:
    """One sold flat, as recorded in a notarial deed.

    ``price`` is the price of the flat itself (``lok_cena_brutto``); the register
    also carries the price of the whole transaction, which can include a garage
    or a parking space, so it is only a fallback.

    ``external_id`` names one sold flat and stays the same when the register is
    published again, see :func:`sale_key`. The ``transaction_id`` names the transaction the flat was sold in, and several
    flats share one: a deed may sell two flats in the same building at once.
    ``source_url`` is the export the sale was read from — the address of the
    file the publisher sends, which is where the sale is verifiable.
    """

    external_id: str
    teryt: str
    address: RCNAddress
    area_sqm: float
    price: float
    transaction_date: date
    market: str = ""
    rooms: Optional[int] = None
    floor: Optional[int] = None
    deed_reference: str = ""
    notary: str = ""
    x: Optional[float] = None
    y: Optional[float] = None
    transaction_id: str = ""
    source_url: str = ""

    @property
    def price_per_sqm(self) -> float:
        return self.price / self.area_sqm if self.area_sqm else 0.0

    @property
    def currency(self) -> str:
        """The RCN records prices in Polish złoty."""
        return "PLN"


def sale_key(sale: RCNTransaction, flat_id: str = "") -> str:
    """The name of a sold flat, made of what its deed says.

    The register gives every row a feature id (``gid``), but a county that is published
    again gives its rows new ones. A sale known by that number was stored once more with
    every refresh. What the deed says does not change: the transaction, the flat, the day,
    the place, the size and the price. The county is not part of it: two counties file
    the sales of some towns, and that is one sale all the same.
    """
    said = (
        sale.transaction_id,
        sale.deed_reference,
        flat_id,
        sale.transaction_date.isoformat(),
        sale.address.city,
        sale.address.street,
        sale.address.number,
        f"{sale.area_sqm:.2f}",
        f"{sale.price:.2f}",
        str(sale.rooms),
        str(sale.floor),
    )
    return hashlib.sha256("|".join(said).encode()).hexdigest()[:24]
