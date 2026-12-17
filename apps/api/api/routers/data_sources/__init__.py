"""Data Sources API Router.

CRUD operations for managing property data sources with sync tracking.

The package is split along the seams of the concern:
- `_router`: the router every part registers its routes on
- `config`: the rules the config of a source has to answer to
- `collect`: the reading of a source into the listings of the catalogue
- `crud`: the reading of a source, the writing of it and its removal
- `sync`: the run of a sync, its history and the health of the source
- `probes`: the test of a source, a connection that is checked without being
  saved

Every part registers its routes on the one router of `_router`, so the OpenAPI
document and the route matching are the ones the endpoints had when they lived
in a single module. The names the endpoints are built on - the reads of the
register, the import chain and the models - are attributes of this package,
and a part reads them through it, so a test that patches one of them here
reaches the endpoint that uses it.
"""

from api.models import (
    DataSourceCreate,
    DataSourceListResponse,
    DataSourceResponse,
    DataSourceSyncResponse,
    DataSourceTestRequest,
    DataSourceTestResponse,
    DataSourceUpdate,
    SyncHistoryResponse,
)
from config.settings import settings
from core.security_utils import sanitize_for_log
from data.places import find_place
from data.rcn.rcn_catalogue import properties_from_deeds
from data.rcn.rcn_models import normalize_text
from data.schemas import Property
from db.database import get_database_url, get_db
from db.models import DataSourceDB, DataSourceSyncHistory
from db.property_transaction_repo import count_transactions, transactions_for
from services.property_import import (
    SUPPORTED_SUFFIXES,
    load_properties,
    properties_from_records,
    save_imported_properties,
    source_suffix,
)

from . import collect, config, crud, probes, sync
from ._router import router
from .collect import (
    _CONTENT_TYPE_SUFFIXES,
    _MAX_SYNC_DOWNLOAD_SECONDS,
    _check_download_size,
    _collect_portal_properties,
    _collect_properties,
    _collect_register_properties,
    _download_url,
    _format_suffix,
    _load_downloaded_file,
    _parse_json,
    _read_source_file,
    _records_from_payload,
    _resolve_source_file,
    _suffix_for,
)
from .config import (
    _MAX_REGISTER_SALES,
    _limit_from_config,
    _parsed_limit,
    _refuse_unusable_config,
    _since_from_config,
    _validate_config,
    _validate_url_no_ssrf,
)
from .crud import (
    _datasource_to_response,
    create_data_source,
    delete_data_source,
    get_data_source,
    list_data_sources,
    update_data_source,
)
from .probes import (
    _test_json_source,
    _test_portal_source,
    _test_register_source,
    _test_url_source,
    test_data_source,
)
from .sync import (
    _STALE_SYNC_MINUTES,
    _STALE_SYNC_REASON,
    SOURCE_KINDS_OF_RECORD,
    _recalculate_health_score,
    _run_sync,
    get_sync_history,
    release_interrupted_syncs,
    sync_data_source,
)

__all__ = [
    "DataSourceCreate",
    "DataSourceDB",
    "DataSourceListResponse",
    "DataSourceResponse",
    "DataSourceSyncHistory",
    "DataSourceSyncResponse",
    "DataSourceTestRequest",
    "DataSourceTestResponse",
    "DataSourceUpdate",
    "Property",
    "SOURCE_KINDS_OF_RECORD",
    "SUPPORTED_SUFFIXES",
    "SyncHistoryResponse",
    "_CONTENT_TYPE_SUFFIXES",
    "_MAX_REGISTER_SALES",
    "_MAX_SYNC_DOWNLOAD_SECONDS",
    "_STALE_SYNC_MINUTES",
    "_STALE_SYNC_REASON",
    "_check_download_size",
    "_collect_portal_properties",
    "_collect_properties",
    "_collect_register_properties",
    "_datasource_to_response",
    "_download_url",
    "_format_suffix",
    "_limit_from_config",
    "_load_downloaded_file",
    "_parse_json",
    "_parsed_limit",
    "_recalculate_health_score",
    "_records_from_payload",
    "_refuse_unusable_config",
    "_resolve_source_file",
    "_read_source_file",
    "_run_sync",
    "_since_from_config",
    "_suffix_for",
    "_test_json_source",
    "_test_portal_source",
    "_test_register_source",
    "_test_url_source",
    "_validate_config",
    "_validate_url_no_ssrf",
    "collect",
    "config",
    "count_transactions",
    "create_data_source",
    "crud",
    "delete_data_source",
    "find_place",
    "get_database_url",
    "get_data_source",
    "get_db",
    "get_sync_history",
    "list_data_sources",
    "load_properties",
    "normalize_text",
    "properties_from_deeds",
    "properties_from_records",
    "probes",
    "release_interrupted_syncs",
    "router",
    "sanitize_for_log",
    "save_imported_properties",
    "settings",
    "source_suffix",
    "sync",
    "sync_data_source",
    "test_data_source",
    "transactions_for",
    "update_data_source",
]
