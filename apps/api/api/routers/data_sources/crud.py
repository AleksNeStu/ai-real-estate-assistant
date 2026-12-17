"""The management of a data source: the reading of it, the writing of it, its removal."""

import logging
import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional

from fastapi import Depends, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.models import (
    DataSourceCreate,
    DataSourceListResponse,
    DataSourceResponse,
    DataSourceUpdate,
)
from core.security_utils import sanitize_for_log
from db.database import get_db
from db.models import DataSourceDB, DataSourceSyncHistory

from ._router import router
from .config import _refuse_unusable_config

logger = logging.getLogger("api.routers.data_sources")


def _datasource_to_response(ds: DataSourceDB) -> DataSourceResponse:
    """Convert DataSourceDB to DataSourceResponse."""
    return DataSourceResponse(
        id=ds.id,
        name=ds.name,
        source_type=ds.source_type,
        config=ds.config,
        status=ds.status,
        last_sync_at=ds.last_sync_at,
        last_sync_status=ds.last_sync_status,
        last_error=ds.last_error,
        total_records=ds.total_records,
        last_records_synced=ds.last_records_synced,
        health_score=ds.health_score,
        consecutive_failures=ds.consecutive_failures,
        auto_sync_enabled=ds.auto_sync_enabled,
        sync_schedule=ds.sync_schedule,
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )


@router.get("", response_model=DataSourceListResponse)
async def list_data_sources(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status_filter: Annotated[Optional[str], Query(alias="status")] = None,
    source_type: Annotated[Optional[str], Query(alias="source_type")] = None,
) -> DataSourceListResponse:
    """List all data sources with pagination and filtering."""
    # Build base query
    base_query = select(DataSourceDB)

    # Apply filters
    if status_filter:
        base_query = base_query.where(DataSourceDB.status == status_filter)
    if source_type:
        base_query = base_query.where(DataSourceDB.source_type == source_type)

    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Get paginated results
    offset = (page - 1) * page_size
    data_query = base_query.order_by(DataSourceDB.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(data_query)
    sources = result.scalars().all()

    return DataSourceListResponse(
        sources=[_datasource_to_response(ds) for ds in sources],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=DataSourceResponse, status_code=status.HTTP_201_CREATED)
async def create_data_source(
    data: DataSourceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DataSourceResponse:
    """Create a new data source configuration."""
    # Validate source_type specific config
    _refuse_unusable_config(data.source_type.value, data.config)

    # Create new data source
    ds = DataSourceDB(
        id=str(uuid.uuid4()),
        name=data.name,
        source_type=data.source_type.value,
        config=data.config,
        status="pending",
        auto_sync_enabled=data.auto_sync_enabled,
        sync_schedule=data.sync_schedule,
    )
    db.add(ds)
    await db.flush()
    await db.refresh(ds)

    logger.info("Created data source %s (%s)", ds.id, ds.name)
    return _datasource_to_response(ds)


@router.get("/{source_id}", response_model=DataSourceResponse)
async def get_data_source(
    source_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DataSourceResponse:
    """Get a specific data source by ID."""
    result = await db.execute(select(DataSourceDB).where(DataSourceDB.id == source_id))
    ds = result.scalar_one_or_none()

    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source {source_id} not found",
        )

    return _datasource_to_response(ds)


@router.patch("/{source_id}", response_model=DataSourceResponse)
async def update_data_source(
    source_id: str,
    data: DataSourceUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DataSourceResponse:
    """Update a data source configuration."""
    result = await db.execute(select(DataSourceDB).where(DataSourceDB.id == source_id))
    ds = result.scalar_one_or_none()

    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source {source_id} not found",
        )

    # Update fields
    update_data = data.model_dump(exclude_unset=True)

    # Validate config if provided
    if "config" in update_data:
        _refuse_unusable_config(ds.source_type, update_data["config"])

    if "source_type" in update_data:
        _refuse_unusable_config(update_data["source_type"], update_data.get("config", ds.config))

    for key, value in update_data.items():
        setattr(ds, key, value)

    ds.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(ds)

    logger.info("Updated data source %s", sanitize_for_log(source_id))
    return _datasource_to_response(ds)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_data_source(
    source_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    confirm: Annotated[bool, Query()] = False,
) -> None:
    """Delete a data source. Requires confirm=true to prevent accidental deletion."""
    if not confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Deletion requires confirm=true query parameter",
        )

    result = await db.execute(select(DataSourceDB).where(DataSourceDB.id == source_id))
    ds = result.scalar_one_or_none()

    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source {source_id} not found",
        )

    # Delete sync history first (cascade should handle this, but be explicit)
    await db.execute(
        delete(DataSourceSyncHistory).where(DataSourceSyncHistory.data_source_id == source_id)
    )

    # Delete the data source
    await db.delete(ds)

    logger.info(
        "Deleted data source %s (%s)", sanitize_for_log(source_id), sanitize_for_log(ds.name)
    )
