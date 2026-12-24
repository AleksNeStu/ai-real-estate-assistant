"""The register is published again every week, and a deed is stored once.

A county that is published again gives every sale a new feature id (`gid`). The import
knew a sale by that id, so each refresh stored the whole county a second time and a
valuation counted one deed two or three times.
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

import data.rcn.rcn_client as rcn_client
import data.rcn.rcn_ingest as rcn_ingest
from data.rcn.rcn_ingest import ingest_voivodeship
from db.models import PropertyTransaction
from tests.fixtures import recorded_rcn_export

pytest.importorskip("pyarrow")

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "rcn" / "krakow_sample.json"
FLATS = 54


@pytest.fixture
def rows() -> list[dict[str, Any]]:
    recorded: list[dict[str, Any]] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return recorded


@pytest.fixture
def publish(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, db_session: AsyncSession) -> Any:
    """Publish these rows as the export of voivodeship 12 and refresh from it."""

    async def _publish(rows: list[dict[str, Any]], **options: Any) -> rcn_ingest.IngestReport:
        export = recorded_rcn_export(rows, tmp_path / "12.parquet")
        monkeypatch.setattr(rcn_client, "download_export", lambda *a, **k: export)
        return await ingest_voivodeship(db_session, "12", since=date(2020, 1, 1), **options)

    return _publish


def _renumbered(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**row, "gid": str(int(row["gid"]) + 7_000_000)} for row in rows]


async def _stored(session: AsyncSession) -> int:
    return await session.scalar(select(func.count(PropertyTransaction.id))) or 0


async def test_new_feature_ids_do_not_store_a_sale_again(
    db_session: AsyncSession, publish: Any, rows: list[dict[str, Any]]
) -> None:
    await publish(rows)

    report = await publish(_renumbered(rows))

    assert await _stored(db_session) == FLATS
    assert (report.inserted, report.known) == (0, FLATS)


async def test_the_copies_an_older_version_stored_go_with_the_next_refresh(
    db_session: AsyncSession, publish: Any, rows: list[dict[str, Any]]
) -> None:
    await publish(rows)
    stored = list(await db_session.scalars(select(PropertyTransaction)))
    columns = [c.name for c in PropertyTransaction.__table__.columns if c.name != "id"]
    for copy in ("63431911", "70098601"):
        db_session.add_all(
            PropertyTransaction(
                **{name: getattr(row, name) for name in columns}
                | {"external_id": f"{copy}-{number}"}
            )
            for number, row in enumerate(stored)
        )
    await db_session.commit()
    assert await _stored(db_session) == 3 * FLATS

    report = await publish(rows)

    assert await _stored(db_session) == FLATS
    assert report.removed == 2 * FLATS


async def test_a_deed_the_county_corrects_replaces_the_one_that_was_wrong(
    db_session: AsyncSession, publish: Any, rows: list[dict[str, Any]]
) -> None:
    await publish(rows)
    corrected = [dict(row) for row in rows]
    kept = next(r for r in corrected if r["lok_cena_brutto"] and r["lok_pow_uzyt"] >= 15)
    kept["lok_cena_brutto"] = 987_654.0

    await publish(corrected)

    assert await _stored(db_session) == FLATS
    prices = set(await db_session.scalars(select(PropertyTransaction.price_brutto)))
    assert 987_654.0 in prices


async def test_a_flat_listed_twice_in_one_export_is_one_sale(
    db_session: AsyncSession, publish: Any, rows: list[dict[str, Any]]
) -> None:
    await publish(rows + _renumbered(rows[:10]))

    assert await _stored(db_session) == FLATS


async def test_a_county_that_is_not_in_the_export_stays(
    db_session: AsyncSession, publish: Any, rows: list[dict[str, Any]]
) -> None:
    await publish(rows)

    await publish([{**row, "teryt": "1262"} for row in rows])

    assert await _stored(db_session) == 2 * FLATS


async def test_a_county_that_lost_most_of_its_sales_is_not_believed(
    db_session: AsyncSession,
    publish: Any,
    rows: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rcn_ingest, "SMALL_COUNTY", 10)
    await publish(rows)

    report = await publish(rows[:5])

    assert await _stored(db_session) == FLATS
    assert report.refused == ("1261",)

    await publish(rows[:5], force_download=True)

    assert await _stored(db_session) == len(
        list(rcn_client.read_export(rcn_client.download_export("12")))
    )


async def test_the_copies_in_two_counties_go_as_well(
    db_session: AsyncSession,
    publish: Any,
    rows: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The county that hands its sales over ends with none. That is no broken export."""
    monkeypatch.setattr(rcn_ingest, "SMALL_COUNTY", 10)
    around = [{**row, "teryt": "1206"} for row in rows]
    await publish(rows)
    for row in await db_session.scalars(select(PropertyTransaction)):
        row.external_id = f"old-{row.external_id}"
    await db_session.commit()
    await publish(around)
    for row in await db_session.scalars(
        select(PropertyTransaction).where(PropertyTransaction.teryt == "1206")
    ):
        row.external_id = f"old-{row.external_id}"
    await db_session.commit()
    assert await _stored(db_session) == 2 * FLATS

    report = await publish(rows + around)

    assert report.refused == ()
    assert await _stored(db_session) == FLATS
    assert set(await db_session.scalars(select(PropertyTransaction.teryt))) == {"1261"}


async def test_a_text_longer_than_its_column_is_cut(
    db_session: AsyncSession, publish: Any, rows: list[dict[str, Any]]
) -> None:
    """PostgreSQL refuses such a row, and with it the voivodeship."""
    long = {**rows[0], "lok_adres": f"MSC:KRAKÓW;UL:TOPOLOWA;NR_PORZ:{'12, ' * 9}"}
    await publish([{**long, "dok_oznaczenie": "Rep. A " * 20}])

    stored = (await db_session.execute(select(PropertyTransaction))).scalar_one()
    assert (len(stored.number or ""), len(stored.deed_reference or "")) == (16, 64)


async def test_a_database_error_stops_no_other_voivodeship(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _refresh(session: Any, code: str, **options: Any) -> rcn_ingest.IngestReport:
        if code == "02":
            raise OperationalError("INSERT anna@example.com", {}, Exception("database is locked"))
        return rcn_ingest.IngestReport(code, 1, 1, 0, "https://example.invalid")

    monkeypatch.setattr(rcn_ingest, "ingest_voivodeship", _refresh)

    broken, whole = await rcn_ingest.ingest_voivodeships(db_session, ["02", "04"])

    assert (broken.failure, whole.inserted) == ("OperationalError", 1)


async def test_a_town_two_counties_file_is_stored_once(
    db_session: AsyncSession, publish: Any, rows: list[dict[str, Any]]
) -> None:
    around = [{**row, "teryt": "1206"} for row in rows]

    await publish(rows + around)
    await publish(around + rows)

    assert await _stored(db_session) == FLATS
    assert set(await db_session.scalars(select(PropertyTransaction.teryt))) == {"1261"}
