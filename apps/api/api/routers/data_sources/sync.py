"""The sync of a data source: the run of it, its history and the health of the source."""

import asyncio
import logging
import uuid
from contextlib import AsyncExitStack
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from api.models import DataSourceSyncResponse, SyncHistoryResponse
from core.security_utils import sanitize_for_log
from data.rcn.rcn_catalogue import deed_name
from data.schemas import Property
from db.database import get_db
from db.models import DataSourceDB, DataSourceSyncHistory
from db.property_transaction_repo import still_stored
from services.property_import import cached_listings, drop_cached_listings

from ._router import router

logger = logging.getLogger("api.routers.data_sources")

# The source kinds whose listings the catalogue takes from the source itself.
# The register is the source of record: the starosta corrects a deed where it
# stands and the register publishes the flat again with the price it was
# registered under, so a listing the register already published is refreshed
# by the newer one instead of being left as it is. Every other source
# publishes a snapshot of what it held when it was read, and a listing it
# already published stays as it is.
SOURCE_KINDS_OF_RECORD = frozenset({"register"})

# A sync is a task of the process that was asked for it: a deployment that is
# replaced in the middle of one leaves the row in `syncing`, and every later
# request to sync that source answers 409 - the source is blocked for ever
# and nothing says why. Measured on the demo, 2026-12-02: the roll that
# brought the provider back interrupted a sync of the register of Warszawa,
# and the source never answered again.
#
# The bound is a margin over the longest sync: a register city takes about a
# minute, so a source that has been "syncing" for longer than this is not
# syncing any more.
_STALE_SYNC_MINUTES = 5
_STALE_SYNC_REASON = "the sync was interrupted - the process that ran it is gone"


def _recalculate_health_score(ds: DataSourceDB) -> float:
    """Calculate health score based on sync history."""
    if ds.consecutive_failures >= 3:
        return 0.0
    if ds.consecutive_failures >= 2:
        return 25.0
    if ds.consecutive_failures >= 1:
        return 50.0
    if ds.last_sync_status == "success":
        return 100.0
    if ds.last_sync_status == "partial":
        return 75.0
    if ds.status == "pending":
        return 0.0
    return 50.0


async def release_interrupted_syncs(db: AsyncSession) -> int:
    """Settle the sources whose sync died with the process that ran it.

    The status goes to `error` and the reason is written down: the source is
    not broken, it was interrupted, and the next request to sync it is
    accepted again. The history row of the interrupted run says `running` for
    the same reason - it did not survive the process either - so it is settled
    as well.

    Returns the number of sources that were freed.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=_STALE_SYNC_MINUTES)
    result = await db.execute(
        select(DataSourceDB).where(
            DataSourceDB.status == "syncing", DataSourceDB.updated_at < cutoff
        )
    )
    stale = list(result.scalars().all())
    if not stale:
        return 0

    now = datetime.now(timezone.utc)
    for ds in stale:
        ds.status = "error"
        ds.last_error = _STALE_SYNC_REASON
        ds.updated_at = now
    await db.execute(
        update(DataSourceSyncHistory)
        .where(DataSourceSyncHistory.status == "running")
        .values(status="failed", completed_at=now, error_message=_STALE_SYNC_REASON)
    )
    await db.commit()

    logger.warning(
        "%d data source(s) were left syncing by a process that is gone - they are free again",
        len(stale),
    )
    return len(stale)


@router.post("/{source_id}/sync", response_model=DataSourceSyncResponse)
async def sync_data_source(
    source_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DataSourceSyncResponse:
    """Trigger a manual sync for a data source."""
    from . import get_database_url

    result = await db.execute(select(DataSourceDB).where(DataSourceDB.id == source_id))
    ds = result.scalar_one_or_none()

    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source {source_id} not found",
        )

    if ds.status == "syncing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Data source is already syncing",
        )

    # Create sync history entry
    sync_record = DataSourceSyncHistory(
        id=str(uuid.uuid4()),
        data_source_id=source_id,
        started_at=datetime.now(timezone.utc),
        status="running",
    )
    db.add(sync_record)

    # Update data source status
    ds.status = "syncing"
    ds.updated_at = datetime.now(timezone.utc)
    await db.flush()

    # The sync runs in a session of its own: the request that triggered it is
    # over by the time the work starts, and a record written on a closed
    # session is a record nobody can read. Its own session reads the rows the
    # request wrote, so they are committed before it starts.
    await db.commit()
    db_url = get_database_url()

    asyncio.create_task(_run_sync(source_id, sync_record.id, db_url))

    logger.info("Triggered sync for data source %s", sanitize_for_log(source_id))

    return DataSourceSyncResponse(
        source_id=source_id,
        status="syncing",
        message="Sync triggered successfully",
        records_processed=0,
        started_at=sync_record.started_at,
    )


async def _drop_what_the_register_dropped(
    session: AsyncSession, store: Any, properties: list[Property]
) -> None:
    """Take out the listings of the city whose deed the register no longer holds.

    A corrected deed is a new sale with a new id, so its listing comes in beside the wrong
    one, which nothing would ever replace.
    """
    one = properties[0]
    listed = await asyncio.to_thread(cached_listings, one.source_platform or "", one.city)
    others = sorted(listed - {prop.id for prop in properties})
    held = await still_stored(session, [deed_name(listing) for listing in others])
    gone = {listing for listing in others if deed_name(listing) not in held}
    if gone:
        await asyncio.to_thread(store.remove_properties, sorted(gone))
        await asyncio.to_thread(drop_cached_listings, gone)


async def _run_sync(source_id: str, sync_id: str, db_url: str) -> None:
    """Sync a data source into the catalogue.

    The properties the source carries are written to the vector store (the
    place the product reads from) and to the JSON cache (the place
    ``/admin/reindex`` reads from), and ``total_records`` counts the
    listings the source carries - not the records that were read, and not a
    running total of the syncs.
    """
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from api.dependencies import get_vector_store
    from db.database import create_engine

    from . import _collect_properties, save_imported_properties

    engine = create_engine(db_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    # The engine is disposed AFTER the session is closed. An engine that is
    # disposed while a session still holds a connection terminates that
    # connection instead of returning it to the pool, and the garbage
    # collector complains about it - once per sync, in the log of a
    # deployment that syncs on a schedule.
    #
    # The exit stack unwinds in reverse: the session leaves first, the
    # engine is disposed second.
    async with AsyncExitStack() as stack:
        stack.push_async_callback(engine.dispose)
        session = await stack.enter_async_context(session_factory())
        source_result = await session.execute(
            select(DataSourceDB).where(DataSourceDB.id == source_id)
        )
        ds = source_result.scalar_one_or_none()
        record_result = await session.execute(
            select(DataSourceSyncHistory).where(DataSourceSyncHistory.id == sync_id)
        )
        sync_record = record_result.scalar_one_or_none()

        if ds is None or sync_record is None:
            logger.error(
                "Sync %s has no data source to run against",
                sanitize_for_log(sync_id),
            )
            return

        try:
            properties = await _collect_properties(ds, session)
            if not properties:
                raise ValueError("no valid properties could be read from the source")

            # The vector store is a blocking client, and the catalogue's own
            # write is a full rewrite of the cache. Both belong in a worker
            # thread: on the event loop a sync stops the whole deployment
            # from answering - on a single-worker deployment, from answering
            # at all.
            store = await asyncio.to_thread(get_vector_store)
            if store is None:
                raise RuntimeError("the vector store is unavailable")

            # The vector store is what the product reads, so it is written
            # first; the cache is what a later reindex reads. A source of
            # record refreshes the listings it already published, so a deed
            # the register corrects reaches the catalogue.
            refresh = ds.source_type in SOURCE_KINDS_OF_RECORD
            await asyncio.to_thread(store.add_properties, properties, refresh=refresh)
            # The count is the catalogue's own answer, and the cache is the
            # catalogue's record: it knows what the catalogue held before the
            # sync - and what the sync added to it. The store's own count is
            # what this process holds in memory, so a deployment that
            # restarted since the last sync would count every listing as a
            # new one.
            added = await asyncio.to_thread(
                save_imported_properties,
                properties,
                ds.name,
                ds.source_type,
                refresh=refresh,
            )
            if refresh:
                await _drop_what_the_register_dropped(session, store, properties)

            # The count is the number of listings the source carries, not a
            # running total of the syncs: the catalogue is a set of listings,
            # so a source that syncs twice still carries the same listings.
            # A listing the catalogue already held under the same id is that
            # same listing - it is not written twice and it is not counted
            # twice either. A listing that was refreshed was there before,
            # so it is not counted as a new one either.
            carried = len(properties)

            # Update sync history as completed
            sync_record.status = "success"
            sync_record.completed_at = datetime.now(timezone.utc)
            sync_record.records_processed = carried
            # The catalogue holds a listing it already has, so a second sync
            # of the same source adds nothing new - the listings are there,
            # they were not written twice.
            sync_record.records_added = added
            sync_record.records_skipped = carried - added
            ds.status = "active"
            ds.last_sync_at = datetime.now(timezone.utc)
            ds.last_sync_status = "success"
            # The error of the failed run is cleared and the counter of the
            # failures is reset BEFORE the health is calculated. The score is
            # computed from those two, so calculating it first left a source
            # that had just recovered looking unhealthy for one more cycle,
            # with the message of a failure that no longer describes it.
            ds.last_error = None
            ds.consecutive_failures = 0
            ds.health_score = _recalculate_health_score(ds)
            ds.total_records = carried
            ds.last_records_synced = carried

        except Exception as e:
            logger.error(
                "Background sync failed for %s: %s",
                sanitize_for_log(source_id),
                sanitize_for_log(e),
            )
            sync_record.status = "failed"
            sync_record.completed_at = datetime.now(timezone.utc)
            sync_record.error_message = str(e)[:500]
            ds.status = "error"
            ds.last_sync_status = "failed"
            ds.last_error = str(e)[:500]
            ds.consecutive_failures = (ds.consecutive_failures or 0) + 1
            ds.health_score = _recalculate_health_score(ds)

        finally:
            ds.updated_at = datetime.now(timezone.utc)
            await session.commit()


@router.get("/{source_id}/history", response_model=SyncHistoryResponse)
async def get_sync_history(
    source_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> SyncHistoryResponse:
    """Get sync history for a data source."""
    # Verify data source exists
    result = await db.execute(select(DataSourceDB).where(DataSourceDB.id == source_id))
    ds = result.scalar_one_or_none()

    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source {source_id} not found",
        )

    # Get total count
    count_query = select(func.count()).where(DataSourceSyncHistory.data_source_id == source_id)
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Get paginated history
    offset = (page - 1) * page_size
    history_query = (
        select(DataSourceSyncHistory)
        .where(DataSourceSyncHistory.data_source_id == source_id)
        .order_by(DataSourceSyncHistory.started_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    # Its own name: `result` already holds the data source, and reusing the
    # name for a different row type is what made mypy read the history rows
    # as data sources.
    history_result = await db.execute(history_query)
    history = history_result.scalars().all()

    from api.models import SyncHistoryItem

    items = [
        SyncHistoryItem(
            id=h.id,
            started_at=h.started_at,
            completed_at=h.completed_at,
            status=h.status,
            records_processed=h.records_processed,
            records_added=h.records_added,
            records_updated=h.records_updated,
            records_skipped=h.records_skipped,
            error_message=h.error_message,
        )
        for h in history
    ]

    return SyncHistoryResponse(
        source_id=source_id,
        history=items,
        total=total,
        page=page,
        page_size=page_size,
    )
