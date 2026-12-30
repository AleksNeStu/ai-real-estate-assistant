"""Bringing the official price register into the database.

GUGiK republishes the whole export of a voivodeship every week. The refresh makes every
county in it what the export says: the new deeds are written, and the ones the county no
longer publishes, because it corrected them, are taken out.

The download and the parse are the slow part, so they run in a worker thread
and the database work stays on the event loop.
"""

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Optional, cast

from sqlalchemy import String
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from data.rcn.rcn_client import (
    RCN_VOIVODESHIPS,
    RcnExportError,
    export_url,
    fetch_transactions,
)
from data.rcn.rcn_models import RCNTransaction, normalize_text
from db.models import PropertyTransaction
from db.property_transaction_repo import county_sales, replace_county

logger = logging.getLogger(__name__)

# The register keeps every deed ever registered. A valuation never looks
# further back than five years, so only the recent ones are stored.
DEFAULT_INGEST_YEARS = 6

# A county that suddenly publishes less than half of what is stored has sent a broken
# export, not sold fewer flats. Under this many sales the share says nothing.
SMALL_COUNTY = 100


@dataclass(frozen=True)
class IngestReport:
    """What one refresh of a voivodeship's export did."""

    voivodeship: str
    fetched: int
    inserted: int
    known: int
    source_url: str
    removed: int = 0
    # The counties whose export was not believed: what is stored of them stays.
    refused: tuple[str, ...] = ()
    # Why the voivodeship could not be refreshed at all.
    failure: str = ""


def default_since(years: int = DEFAULT_INGEST_YEARS) -> date:
    """The oldest deed worth storing."""
    return date.today() - timedelta(days=365 * years + 1)


def _fits(column: str, value: str) -> str:
    """What a column has room for. SQLite takes more, and PostgreSQL refuses the row."""
    kind = cast(String, PropertyTransaction.__table__.columns[column].type)
    return value[: kind.length]


def to_row(transaction: RCNTransaction, source_url: str) -> PropertyTransaction:
    """Turn a transaction into the row that stores it."""
    return PropertyTransaction(
        external_id=transaction.external_id,
        transaction_id=_fits("transaction_id", transaction.transaction_id) or None,
        deed_reference=_fits("deed_reference", transaction.deed_reference) or None,
        teryt=transaction.teryt or None,
        city=_fits("city", transaction.address.city),
        city_norm=_fits("city_norm", normalize_text(transaction.address.city)),
        street=_fits("street", transaction.address.street),
        street_norm=_fits("street_norm", normalize_text(transaction.address.street)),
        number=_fits("number", transaction.address.number) or None,
        area_sqm=transaction.area_sqm,
        rooms=transaction.rooms,
        floor=transaction.floor,
        price_brutto=transaction.price,
        currency=transaction.currency,
        transaction_date=transaction.transaction_date,
        market_type=transaction.market or None,
        source="rcn",
        source_url=source_url,
        x_2180=transaction.x,
        y_2180=transaction.y,
    )


async def store_transactions(
    session: AsyncSession,
    transactions: list[RCNTransaction],
    source_url: str,
    since: Optional[date] = None,
    believe: bool = False,
) -> tuple[int, int, int, tuple[str, ...]]:
    """Make the counties of these sales hold these sales, and nothing else.

    Returns how many were written, how many were known, how many were taken out, and the
    counties that were left as they are. A county that is not in the export is not
    touched. Each one is a transaction of its own, so a reader sees it before or after.
    """
    # What each county filed is what the guard below counts, and every county of the export
    # is visited: one that hands all its sales over still has the old ones taken out.
    filed: dict[str, set[str]] = defaultdict(set)
    for sale in transactions:
        filed[sale.teryt].add(sale.external_id)
    # Some towns are filed by two counties. A city that is a county of its own has the
    # higher code, so the last one keeps the sale.
    once = {
        sale.external_id.rpartition("-")[2]: sale
        for sale in sorted(transactions, key=lambda sale: sale.teryt)
    }
    counties: dict[str, dict[str, RCNTransaction]] = {teryt: {} for teryt in filed}
    for sale in once.values():
        counties[sale.teryt][sale.external_id] = sale

    written = known = removed = 0
    refused = []
    for teryt, sales in sorted(counties.items()):
        stored, different = await county_sales(session, teryt, since)
        if not believe and different >= SMALL_COUNTY and len(filed[teryt]) < different / 2:
            logger.warning(
                "County %s: %s sale(s) in the export, %s stored. The export is not believed.",
                teryt,
                len(filed[teryt]),
                different,
            )
            refused.append(teryt)
            continue
        new = [sale for name, sale in sales.items() if name not in stored]
        gone = stored - sales.keys()
        if new or gone:
            await replace_county(session, gone, (to_row(sale, source_url) for sale in new))
        written += len(new)
        known += len(sales) - len(new)
        removed += len(gone)
    return written, known, removed, tuple(refused)


async def ingest_voivodeship(
    session: AsyncSession,
    teryt_code: str,
    since: Optional[date] = None,
    cache_dir: Optional[Path] = None,
    force_download: bool = False,
) -> IngestReport:
    """Fetch one voivodeship's export and make what is stored say the same.

    With `force_download` a county that lost most of its sales is believed as well.
    """
    since = since or default_since()
    url = export_url(teryt_code)

    logger.info("Reading the RCN export for %s (since %s)", teryt_code, since)
    transactions = await asyncio.to_thread(
        fetch_transactions, teryt_code, since, cache_dir, force_download
    )

    inserted, known, removed, refused = await store_transactions(
        session, transactions, url, since, believe=force_download
    )
    logger.info(
        "RCN %s: %s sale(s) read, %s already stored, %s written, %s taken out",
        teryt_code,
        len(transactions),
        known,
        inserted,
        removed,
    )
    return IngestReport(
        voivodeship=teryt_code,
        fetched=len(transactions),
        inserted=inserted,
        known=known,
        source_url=url,
        removed=removed,
        refused=refused,
    )


async def ingest_voivodeships(
    session: AsyncSession,
    voivodeships: Optional[list[str]] = None,
    since: Optional[date] = None,
    cache_dir: Optional[Path] = None,
    force_download: bool = False,
) -> list[IngestReport]:
    """Refresh the voivodeships, all of them by default. One that fails stops no other."""
    reports = []
    for code in voivodeships or list(RCN_VOIVODESHIPS):
        try:
            report = await ingest_voivodeship(
                session,
                code,
                since=since,
                cache_dir=cache_dir,
                force_download=force_download,
            )
        except (RcnExportError, SQLAlchemyError) as exc:
            await session.rollback()
            # A database error repeats the statement and its values: its kind is enough.
            why = str(exc) if isinstance(exc, RcnExportError) else type(exc).__name__
            logger.error("RCN %s was not refreshed: %s", code, why)
            report = IngestReport(code, 0, 0, 0, export_url(code), failure=why)
        reports.append(report)
    return reports


async def _run() -> int:
    """Refresh the register from the command line. The exit code says whether all of it was."""
    import argparse

    from db.database import get_db_context, without_limits

    parser = argparse.ArgumentParser(description="Refresh the official price register.")
    parser.add_argument(
        "--teryt",
        action="append",
        choices=sorted(RCN_VOIVODESHIPS),
        help="The voivodeship to refresh, by its code; repeatable. All sixteen by default.",
    )
    parser.add_argument(
        "--years",
        type=int,
        default=DEFAULT_INGEST_YEARS,
        help="How many years of deeds to keep.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Download again, and believe a county that lost most of its sales.",
    )
    arguments = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    since = default_since(arguments.years)

    async with get_db_context() as session:
        await without_limits(session)
        reports = await ingest_voivodeships(
            session,
            voivodeships=arguments.teryt,
            since=since,
            force_download=arguments.force,
        )

    for report in reports:
        if report.failure:
            print(f"{report.voivodeship}: not refreshed. {report.failure}")
            continue
        print(
            f"{report.voivodeship}: {report.inserted} written, {report.known} already known, "
            f"{report.removed} taken out, {report.fetched} read — {report.source_url}"
        )
        if report.refused:
            print(f"{report.voivodeship}: left as they were: {', '.join(report.refused)}")
    return int(any(report.failure or report.refused for report in reports))


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_run()))
