"""How far the estimate is from what was paid, county by county.

    python -m services.deed_backtest                  # the register of this installation
    python -m services.deed_backtest deeds.csv.gz     # a file with the same columns

Each sale of the last months is valued as if it had not happened yet: from the deeds
before its day, without the other flats of the same deed. The answer is held against
the price that was paid. The result is written to `data/rcn/accuracy.json`, which the
application shows next to every valuation - the poor counties as well as the good ones.
"""

import asyncio
import csv
import gzip
import json
import random
import statistics
import sys
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Optional, TextIO

import numpy as np

from data.rcn.rcn_models import RCNAddress, RCNTransaction
from services.deed_valuation import (
    AREA_BAND,
    REACH_METRES,
    WINDOW_DAYS,
    Flat,
    most_alike,
    worth,
)

RESULT = Path(__file__).resolve().parents[1] / "data" / "rcn" / "accuracy.json"
SECONDARY = "rynekWtorny"

# The sales that are valued: of the last nine months, so many of each county, the same
# ones on every run. A county with fewer is not judged.
TESTED_DAYS, TESTED, FEWEST = 270, 200, 50
COLUMNS = (
    "external_id transaction_id teryt city street number area_sqm rooms floor price_brutto"
    " transaction_date market_type x_2180 y_2180"
).split()


@lru_cache(maxsize=1)
def measured() -> Optional[dict[str, Any]]:
    """What the backtest found, or nothing where it was never run."""
    try:
        found: dict[str, Any] = json.loads(RESULT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return found if found.get("tested") else None


def measured_in(county: str) -> Optional[dict[str, Any]]:
    """What it found in one county, when enough sales were tested there."""
    found: Optional[dict[str, Any]] = (measured() or {}).get("counties", {}).get(county)
    return found


def _sale(row: dict[str, Any]) -> Optional[RCNTransaction]:
    """A row as a sale. One that says no price, area, day or place is of no use here."""
    try:
        area, price = float(row["area_sqm"]), float(row["price_brutto"])
        x, y = float(row["x_2180"]), float(row["y_2180"])
        day = date.fromisoformat(str(row["transaction_date"])[:10])
    except (TypeError, ValueError):
        return None
    if not 12 <= area <= 300 or price <= 0:
        return None
    return RCNTransaction(
        external_id=row["external_id"],
        teryt=row["teryt"] or "",
        address=RCNAddress(row["city"] or "", row["street"] or "", row["number"] or ""),
        area_sqm=area,
        price=price,
        transaction_date=day,
        market=row["market_type"] or "",
        x=x,
        y=y,
        transaction_id=row["transaction_id"] or "",
    )


def _figures(tested: int, answers: list[tuple[float, bool]]) -> dict[str, Any]:
    """What the errors of some estimates say, each with whether the price was in the range."""
    errors = [error for error, _ in answers]
    return {
        "tested": tested,
        "answered": round(len(answers) / tested, 3),
        "median_error": round(statistics.median(errors), 3),
        "within_10": round(sum(error <= 0.1 for error in errors) / len(errors), 3),
        "within_20": round(sum(error <= 0.2 for error in errors) / len(errors), 3),
        "in_range": round(sum(inside for _, inside in answers) / len(answers), 3),
    }


def judge_county(
    sales: list[RCNTransaction], today: date
) -> Optional[tuple[int, list[tuple[float, bool]]]]:
    """How many sales of a county were valued, and how far each estimate was from the price."""
    sales = [sale for sale in sales if sale.market == SECONDARY and sale.transaction_date <= today]
    late = today - timedelta(days=TESTED_DAYS)
    middle = statistics.median([sale.price_per_sqm for sale in sales]) if sales else 0
    # A share of a flat or a gift is no price to be measured against.
    asked = [
        sale
        for sale in sales
        if sale.transaction_date > late and 0.3 * middle <= sale.price_per_sqm <= 3 * middle
    ]
    if len(asked) < FEWEST:
        return None
    asked.sort(key=lambda sale: sale.external_id)
    asked = random.Random(2026).sample(asked, min(TESTED, len(asked)))  # nosec B311 - a sample
    x, y = np.array([s.x for s in sales]), np.array([s.y for s in sales])
    area = np.array([s.area_sqm for s in sales])
    day = np.array([s.transaction_date.toordinal() for s in sales])

    answers = []
    for sale in asked:
        on = sale.transaction_date.toordinal()
        # The same limits the valuation has, so it is asked about hundreds and not all.
        near = (
            (np.hypot(x - sale.x, y - sale.y) <= REACH_METRES)
            & (np.abs(area - sale.area_sqm) <= AREA_BAND * sale.area_sqm)
            & (day < on)
            & (day >= on - WINDOW_DAYS)
        )
        others = [
            sales[i]
            for i in np.flatnonzero(near)
            if not sale.transaction_id or sales[i].transaction_id != sale.transaction_id
        ]
        flat = Flat(city=sale.address.city, street=sale.address.street, area_sqm=sale.area_sqm)
        deeds = most_alike(flat, others, sale.transaction_date, (sale.x or 0, sale.y or 0))
        answer = worth(sale.area_sqm, deeds)
        if answer.estimate is None or answer.low is None or answer.high is None:
            continue
        error = abs(answer.estimate - sale.price) / sale.price
        answers.append((error, answer.low <= sale.price <= answer.high))
    return (len(asked), answers) if len(answers) >= FEWEST / 2 else None


def by_county(sales: Iterable[RCNTransaction]) -> dict[str, list[RCNTransaction]]:
    counties: dict[str, list[RCNTransaction]] = defaultdict(list)
    for sale in sales:
        if len(sale.teryt) >= 4:
            counties[sale.teryt[:4]].append(sale)
    return counties


class Measurement:
    """Every county with enough sales, and all of them together."""

    def __init__(self, today: Optional[date] = None):
        self.today = today or date.today()
        self.counties: dict[str, dict[str, Any]] = {}
        self._everybody: list[tuple[float, bool]] = []

    def take(self, code: str, sales: list[RCNTransaction]) -> None:
        result = judge_county(sales, self.today)
        if result:
            self.counties[code] = _figures(*result)
            self._everybody += result[1]

    def result(self) -> dict[str, Any]:
        tested = sum(one["tested"] for one in self.counties.values())
        return {
            "measured_on": self.today.isoformat(),
            **(_figures(tested, self._everybody) if self._everybody else {"tested": 0}),
            "counties": dict(sorted(self.counties.items())),
        }


def backtest(sales: Iterable[RCNTransaction], today: Optional[date] = None) -> dict[str, Any]:
    measurement = Measurement(today)
    for code, of_it in by_county(sales).items():
        measurement.take(code, of_it)
    return measurement.result()


def _from_file(file: TextIO) -> Iterable[RCNTransaction]:
    for row in csv.DictReader(file):
        sale = _sale(row)
        if sale:
            yield sale


async def _from_database() -> dict[str, Any]:
    """The same, a county at a time: the whole country does not fit into a small server."""
    from sqlalchemy import select

    from db.database import get_session_factory
    from db.models import PropertyTransaction

    columns = [getattr(PropertyTransaction, name) for name in COLUMNS]
    teryt = PropertyTransaction.teryt
    measurement = Measurement()
    async with get_session_factory()() as session:
        for code in sorted(filter(None, await session.scalars(select(teryt).distinct()))):
            rows = await session.execute(select(*columns).where(teryt == code))
            sales = [_sale(dict(zip(COLUMNS, row, strict=True))) for row in rows]
            for county, of_it in by_county(sale for sale in sales if sale).items():
                measurement.take(county, of_it)
    return measurement.result()


async def _main(source: Optional[str]) -> None:
    if source:
        opened: Any = gzip.open if source.endswith(".gz") else open
        with opened(source, "rt", encoding="utf-8") as file:
            result = backtest(_from_file(file))
    else:
        result = await _from_database()
    RESULT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(  # noqa: T201 - this is a command
        f"{len(result['counties'])} counties, {result['tested']} sales valued. "
        f"Half of the estimates are within {result.get('median_error', 0):.1%} of the price."
    )


if __name__ == "__main__":
    asyncio.run(_main(sys.argv[1] if len(sys.argv) > 1 else None))
