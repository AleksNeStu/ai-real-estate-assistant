"""Ingestion, portal, data-source and bulk-job models."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class IngestRequest(BaseModel):
    """Request model for data ingestion."""

    file_urls: Optional[List[str]] = None
    force: bool = False
    # Excel-specific options
    sheet_name: Optional[str] = Field(
        None, description="Excel sheet name to load (for .xlsx, .xls, .ods files)"
    )
    header_row: Optional[int] = Field(
        0, ge=0, description="Header row number for Excel files (0-indexed)"
    )
    source_name: Optional[str] = Field(
        None, description="Optional source name for tracking (e.g., 'properties_2024_q1')"
    )


class IngestResponse(BaseModel):
    """Response model for data ingestion."""

    message: str
    properties_processed: int
    errors: List[str] = []
    source_type: Optional[str] = None
    source_name: Optional[str] = None
    # The data source that reads the file of an upload. The id and the name
    # are there when the file was kept; the error is there when it was not,
    # because a source that names a file that is not there is worse than no
    # source at all - so the failure is never silent.
    data_source_id: Optional[str] = None
    data_source_name: Optional[str] = None
    data_source_error: Optional[str] = None


class ExcelSheetsRequest(BaseModel):
    """Request model for getting Excel sheet names."""

    file_url: str = Field(..., description="URL to Excel file")


class ExcelSheetsResponse(BaseModel):
    """Response model for Excel sheet names."""

    file_url: str
    sheet_names: List[str]
    default_sheet: Optional[str] = None
    row_count: Dict[str, int] = Field(default_factory=dict, description="Row count per sheet")


class ReindexRequest(BaseModel):
    """Request model for reindexing."""

    clear_existing: bool = False


class ReindexResponse(BaseModel):
    """Response model for reindexing."""

    message: str
    count: int


# Portal/API Integration Models for TASK-006
class PortalFiltersRequest(BaseModel):
    """Request model for portal data fetching with filters."""

    portal: str = Field(..., description="Portal adapter name (e.g., 'otodom', 'idealista')")
    city: Optional[str] = Field(None, description="City to search in")
    min_price: Optional[float] = Field(None, ge=0, description="Minimum price filter")
    max_price: Optional[float] = Field(None, ge=0, description="Maximum price filter")
    min_rooms: Optional[float] = Field(None, ge=0, description="Minimum number of rooms")
    max_rooms: Optional[float] = Field(None, ge=0, description="Maximum number of rooms")
    property_type: Optional[str] = Field(None, description="Property type (apartment, house, etc.)")
    listing_type: Optional[str] = Field("rent", description="Listing type (rent, sale)")
    limit: int = Field(100, ge=1, le=500, description="Maximum results to fetch")
    source_name: Optional[str] = Field(
        None, description="Optional source name for tracking (e.g., 'warsaw_rentals')"
    )


class PortalIngestResponse(BaseModel):
    """Response model for portal data ingestion."""

    success: bool
    message: str
    portal: str
    properties_processed: int
    source_type: str = "portal"
    source_name: Optional[str] = None
    errors: List[str] = Field(default_factory=list)
    filters_applied: Optional[Dict[str, Any]] = None


class PortalAdapterInfo(BaseModel):
    """Information about a portal adapter."""

    name: str
    display_name: str
    configured: bool
    has_api_key: bool = False
    rate_limit: Optional[Dict[str, int]] = None


class PortalAdaptersResponse(BaseModel):
    """Response model for listing available portal adapters."""

    adapters: List[PortalAdapterInfo]
    count: int


class DataSourceType(str, Enum):
    """Type of data source."""

    FILE_UPLOAD = "file_upload"
    URL = "url"
    PORTAL_API = "portal_api"
    JSON = "json"
    REGISTER = "register"


class DataSourceStatus(str, Enum):
    """Status of a data source."""

    PENDING = "pending"
    ACTIVE = "active"
    SYNCING = "syncing"
    ERROR = "error"
    DISABLED = "disabled"


class SyncStatus(str, Enum):
    """Status of a sync operation."""

    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"


class DataSourceCreate(BaseModel):
    """Request model for creating a data source."""

    name: str = Field(..., min_length=1, max_length=255, description="Display name")
    description: Optional[str] = Field(None, description="Optional description")
    source_type: DataSourceType = Field(..., description="Type of data source")
    config: Dict[str, Any] = Field(
        ...,
        description=(
            "Source configuration. For file_upload: {filename, size_bytes, file_path?} "
            "- a file_path names a file of the uploads directory of the deployment. "
            "For url: {url, sheet_name?, header_row?}. "
            "For portal_api: {portal, city, filters?}. "
            "For register: {city, since?, limit?} - the official price register of one city."
        ),
    )
    auto_sync_enabled: bool = Field(default=False, description="Enable automatic sync")
    sync_schedule: Optional[str] = Field(
        None, description="Cron expression for scheduling (e.g., '0 0 * * *' for daily)"
    )


class DataSourceUpdate(BaseModel):
    """Request model for updating a data source."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    auto_sync_enabled: Optional[bool] = None
    sync_schedule: Optional[str] = None
    status: Optional[DataSourceStatus] = None


class DataSourceResponse(BaseModel):
    """Response model for a single data source."""

    id: str
    name: str
    description: Optional[str] = None
    source_type: str
    config: Dict[str, Any]
    status: str
    last_sync_at: Optional[datetime] = None
    last_sync_status: Optional[str] = None
    last_sync_duration_ms: Optional[int] = None
    last_error: Optional[str] = None
    total_records: int
    last_records_synced: Optional[int] = None
    health_score: float
    consecutive_failures: int
    auto_sync_enabled: bool
    sync_schedule: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DataSourceListResponse(BaseModel):
    """Response model for listing data sources."""

    sources: List[DataSourceResponse]
    total: int
    page: int
    page_size: int


class DataSourceSyncRequest(BaseModel):
    """Request model for triggering a sync."""

    source_id: str = Field(..., description="ID of the data source to sync")


class DataSourceSyncResponse(BaseModel):
    """Response model for sync operation."""

    source_id: str
    status: str
    message: str
    records_processed: int = 0
    started_at: datetime


class DataSourceTestRequest(BaseModel):
    """Request model for testing connection."""

    source_type: DataSourceType
    config: Dict[str, Any] = Field(
        ...,
        description=(
            "Configuration to test. For url: {url, sheet_name?}. "
            "For portal_api: {portal, city, filters?}"
        ),
    )


class DataSourceTestResponse(BaseModel):
    """Response model for connection test."""

    success: bool
    message: str
    details: Optional[Dict[str, Any]] = Field(
        None, description="Additional details (e.g., sheet names, row count)"
    )


class SyncHistoryItem(BaseModel):
    """Single sync history item."""

    id: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    status: str
    records_processed: int
    records_added: int
    records_updated: int
    records_skipped: int
    error_message: Optional[str] = None


class SyncHistoryResponse(BaseModel):
    """Response model for sync history."""

    source_id: str
    history: List[SyncHistoryItem]
    total: int


class BulkJobType(str, Enum):
    """Type of bulk job."""

    IMPORT = "import"
    EXPORT = "export"


class BulkJobSourceType(str, Enum):
    """Source type for bulk jobs."""

    URL = "url"
    FILE_UPLOAD = "file_upload"
    PORTAL_API = "portal_api"
    SEARCH = "search"


class BulkJobStatus(str, Enum):
    """Status of a bulk job."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class BulkImportRequest(BaseModel):
    """Request model for starting a bulk import job."""

    source_type: BulkJobSourceType = Field(..., description="Type of import source")
    config: Dict[str, Any] = Field(
        ...,
        description=(
            "Import configuration. For url: {file_urls, sheet_name?, "
            "header_row?}. For file_upload: {temp_file_path, filename}. "
            "For portal_api: {portal, city, filters?}"
        ),
    )
    source_name: Optional[str] = Field(None, description="Optional name for tracking the import")


class BulkExportRequest(BaseModel):
    """Request model for starting a bulk export job."""

    format: str = Field(..., description="Export format: csv, json, excel, parquet, markdown, pdf")
    source_type: BulkJobSourceType = Field(
        default=BulkJobSourceType.SEARCH, description="Source type for export"
    )
    config: Dict[str, Any] = Field(
        ...,
        description=(
            "Export configuration. For search: {query, filters?, limit?}. "
            "For property_ids: {property_ids}"
        ),
    )
    columns: Optional[List[str]] = Field(None, description="Columns to include in export")
    include_header: bool = Field(default=True, description="Include header row")


class BulkJobResponse(BaseModel):
    """Response model for a single bulk job."""

    id: str
    job_type: str
    source_type: str
    status: str
    records_total: int
    records_processed: int
    records_failed: int
    progress_percent: float
    result_url: Optional[str] = None
    result_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class BulkJobListResponse(BaseModel):
    """Response model for listing bulk jobs."""

    jobs: List[BulkJobResponse]
    total: int
    page: int
    page_size: int


class BulkJobCreateResponse(BaseModel):
    """Response model after creating a bulk job."""

    id: str
    job_type: str
    status: str
    message: str
    created_at: datetime
