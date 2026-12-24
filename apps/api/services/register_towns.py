"""Which town is meant, when several have the same name.

The register knows a town by its name and the county that filed the sale. A name alone
puts the sales of Dobra near Police beside those of Dobra near Łobez, and an estimate
made of both is right for neither.
"""

import math
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

from data.rcn.counties import city_of, county_name
from data.rcn.rcn_client import RCN_VOIVODESHIPS
from db.property_transaction_repo import TownSales

# A town on the edge of two counties is filed by both. Two towns of one name are farther
# apart than this.
ONE_TOWN_METRES = 15_000

# With fewer sales a town has no estimate, so nobody is asked whether they mean it.
WORTH_ASKING = 8


@dataclass(frozen=True)
class Town:
    """A town of the register: the counties that file it, the main one first."""

    counties: tuple[str, ...]
    sales: int
    x: Optional[float] = None
    y: Optional[float] = None

    @property
    def county(self) -> str:
        return self.counties[0][:4]


def _together(town: Town, part: TownSales) -> bool:
    if town.x is None or town.y is None or part.x is None or part.y is None:
        return False
    return math.hypot(town.x - part.x, town.y - part.y) <= ONE_TOWN_METRES


def towns_of(parts: Iterable[TownSales]) -> list[Town]:
    """The towns that have one name, the one with the most sales first."""
    towns: list[Town] = []
    for part in sorted(parts, key=lambda part: -part.sales):
        for at, town in enumerate(towns):
            if _together(town, part):
                towns[at] = Town(
                    (*town.counties, part.teryt), town.sales + part.sales, town.x, town.y
                )
                break
        else:
            towns.append(Town((part.teryt,), part.sales, part.x, part.y))
    return sorted(towns, key=lambda town: -town.sales)


def the_town(towns: Sequence[Town], county: str = "") -> Optional[Town]:
    """The town that is meant, or nothing when that has to be asked."""
    if county:
        return next((t for t in towns if county in (code[:4] for code in t.counties)), None)
    if len(towns) > 1 and towns[1].sales >= WORTH_ASKING:
        return None
    return towns[0] if towns else None


def where(teryt: str) -> tuple[Optional[str], Optional[str]]:
    """The county of a code and its voivodeship. A city that is its own county has none."""
    county = None if city_of(teryt) else county_name(teryt)
    return county, RCN_VOIVODESHIPS.get(teryt[:2])
