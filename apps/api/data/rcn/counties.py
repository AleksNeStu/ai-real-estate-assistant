"""The counties the register is published by, and which of them name no town.

A starost files the sales of one county, and some file them without any address. In a
county that is one city the code still says which city it is. Anywhere else the town is
not known, so the sale is of no use to a valuation, and a reader is told so.

`counties.json` holds the names (Statistics Poland, Local Data Bank) and the counties that
named no town when the exports were last read. `python -m data.rcn.counties` reads the
downloaded exports again and writes the second part anew.
"""

import json
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

FILE = Path(__file__).with_name("counties.json")
CITY = "m. "

# A county that names a town in fewer of its sales than this names none.
NAMED = 0.05


@lru_cache(maxsize=1)
def _known() -> dict[str, Any]:
    known: dict[str, Any] = json.loads(FILE.read_text(encoding="utf-8"))
    return known


NAMES: tuple[str, ...] = tuple(_known()["names"])


def county_name(teryt: str) -> Optional[str]:
    """What the county is called: `krakowski`, or `Kraków` for a county that is a city."""
    name: Optional[str] = _known()["names"].get(teryt[:4])
    return name.removeprefix(CITY) if name else None


def city_of(teryt: str) -> Optional[str]:
    """The city a county is, when it is one."""
    name = _known()["names"].get(teryt[:4], "")
    return name.removeprefix(CITY) if name.startswith(CITY) else None


def without_town() -> list[str]:
    """The codes of the counties whose sales name no town."""
    return list(_known()["without_town"])


def _measure(folder: Path) -> list[str]:
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    silent = []
    for path in sorted(folder.glob("*.parquet")):
        table = pq.read_table(
            path, columns=["teryt", "lok_adres"], filters=[("lok_funkcja", "=", "mieszkalna")]
        )
        named = pc.fill_null(pc.match_substring_regex(table["lok_adres"], "MSC:[^;]"), False)
        shares = (
            table.append_column("named", pc.cast(named, "int8"))
            .group_by("teryt")
            .aggregate([("named", "mean")])
            .to_pylist()
        )
        silent += [one["teryt"] for one in shares if one["named_mean"] < NAMED]
    return sorted(code for code in silent if not city_of(code))


if __name__ == "__main__":
    from data.rcn.rcn_client import DEFAULT_CACHE_DIR

    found = _measure(DEFAULT_CACHE_DIR)
    if not found:
        sys.exit(f"No export in {DEFAULT_CACHE_DIR}. Run `python -m data.rcn.rcn_ingest` first.")
    fresh = {**_known(), "measured_on": date.today().isoformat(), "without_town": found}
    FILE.write_text(json.dumps(fresh, ensure_ascii=False, indent=1) + "\n", "utf-8", newline="\n")
    print(f"{len(found)} counties name no town.")  # noqa: T201 - this is a command
