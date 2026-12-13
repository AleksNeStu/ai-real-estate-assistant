/**
 * Admin, model-catalog, data-source, connector and bulk-job types.
 *
 * Part of the `@/lib/types` package.
 */

export interface ModelPricing {
  input_price_per_1m: number;
  output_price_per_1m: number;
  currency: string;
}

export interface ModelCatalogItem {
  id: string;
  display_name: string;
  provider_name: string;
  context_window: number;
  pricing: ModelPricing | null;
  capabilities: string[];
  description: string | null;
  recommended_for: string[];
}

export interface ModelProviderCatalog {
  name: string;
  display_name: string;
  is_local: boolean;
  requires_api_key: boolean;
  models: ModelCatalogItem[];
  runtime_available?: boolean | null;
  available_models?: string[] | null;
  runtime_error?: string | null;
}

export interface ModelRuntimeTestResponse {
  provider: string;
  is_local: boolean;
  runtime_available?: boolean | null;
  available_models?: string[] | null;
  runtime_error?: string | null;
}

/**
 * What one provider serves right now, against what the catalogue says.
 *
 * The catalogue is a claim and it goes stale: a provider retires a model or
 * ships a new one. This is the provider's own answer - the models it serves
 * today, the catalogue models it no longer offers, and the models it offers
 * that the catalogue does not name.
 */
export interface LiveProviderModels {
  provider: string;
  display_name: string;
  reachable: boolean;
  models: string[];
  source: string;
  error: string | null;
  checked_at: string;
  gone: string[];
  new: string[];
}

export interface ModelPreferences {
  preferred_provider: string | null;
  preferred_model: string | null;
}

export interface PromptTemplateVariableInfo {
  name: string;
  description: string;
  required: boolean;
  example?: string | null;
}

export interface PromptTemplateInfo {
  id: string;
  title: string;
  category: string;
  description: string;
  template_text: string;
  variables: PromptTemplateVariableInfo[];
}

export interface PromptTemplateApplyResponse {
  template_id: string;
  rendered_text: string;
}

// Admin API types for data ingestion
export interface IngestRequest {
  file_urls?: string[];
  force?: boolean;
  sheet_name?: string;
  header_row?: number;
  source_name?: string;
}

export interface IngestResponse {
  message: string;
  properties_processed: number;
  errors: string[];
  source_type?: string;
  source_name?: string;
  /** The data source that reads the file of the upload, when it was kept. */
  data_source_id?: string;
  data_source_name?: string;
  /** Why there is no data source, when the file could not be kept. */
  data_source_error?: string;
}

export interface ExcelSheetsRequest {
  file_url: string;
}

export interface ExcelSheetsResponse {
  file_url: string;
  sheet_names: string[];
  default_sheet?: string;
  row_count: Record<string, number>;
}

// Portal/API Integration types for TASK-006
export interface PortalAdapterInfo {
  name: string;
  display_name: string;
  configured: boolean;
  has_api_key: boolean;
  rate_limit?: { requests: number; window_seconds: number } | null;
}

export interface PortalAdaptersResponse {
  adapters: PortalAdapterInfo[];
  count: number;
}

export interface PortalFiltersRequest {
  portal: string;
  city?: string;
  min_price?: number;
  max_price?: number;
  min_rooms?: number;
  max_rooms?: number;
  property_type?: string;
  listing_type?: string;
  limit?: number;
  source_name?: string;
}

export interface PortalIngestResponse {
  success: boolean;
  message: string;
  portal: string;
  properties_processed: number;
  source_type: string;
  source_name?: string;
  errors: string[];
  filters_applied?: Record<string, unknown>;
}

// =============================================================================
// Data Sources Types (Task #79)
// =============================================================================

export type DataSourceType = 'file_upload' | 'url' | 'portal_api' | 'json' | 'register';
export type DataSourceStatus = 'pending' | 'active' | 'syncing' | 'error' | 'disabled';
export type SyncStatus = 'pending' | 'running' | 'success' | 'failed' | 'partial';

export interface DataSource {
  id: string;
  name: string;
  source_type: DataSourceType;
  config: Record<string, unknown>;
  status: DataSourceStatus;
  last_sync_at?: string;
  last_sync_status?: SyncStatus;
  last_error?: string;
  total_records: number;
  health_score: number;
  consecutive_failures: number;
  auto_sync_enabled: boolean;
  sync_schedule?: string;
  created_at: string;
  updated_at: string;
}

export interface DataSourceCreate {
  name: string;
  source_type: DataSourceType;
  config: Record<string, unknown>;
  auto_sync_enabled?: boolean;
  sync_schedule?: string;
}

export interface DataSourceUpdate {
  name?: string;
  config?: Record<string, unknown>;
  auto_sync_enabled?: boolean;
  sync_schedule?: string;
  status?: DataSourceStatus;
}

export interface DataSourceListResponse {
  sources: DataSource[];
  total: number;
  page: number;
  page_size: number;
}

export interface DataSourceSyncResponse {
  source_id: string;
  status: string;
  message: string;
  records_processed: number;
  started_at: string;
}

export interface DataSourceTestRequest {
  source_type: DataSourceType;
  config: Record<string, unknown>;
}

export interface DataSourceTestResponse {
  success: boolean;
  message: string;
  details?: Record<string, unknown>;
}

// =============================================================================
// Task #71: MCP Connector Registry Types
// ============================================================================

export interface MCPConnectorInfo {
  name: string;
  display_name: string;
  description: string;
  enabled: boolean;
  edition: string;
  status: 'active' | 'disabled' | 'error' | 'not_instantiated' | 'unknown';
  accessible_in_ce: boolean;
  registered: boolean;
  has_instance: boolean;
  requires_api_key: boolean;
  supports_streaming: boolean;
  min_edition: string;
  last_health_check?: string;
  error_message?: string;
}

export interface MCPConnectorsListResponse {
  connectors: MCPConnectorInfo[];
  edition: string;
  total: number;
}

export interface MCPConnectorDetailResponse extends MCPConnectorInfo {
  rate_limit?: {
    connector_name: string;
    requests_per_minute: number;
    burst_size: number;
    enabled: boolean;
    current_requests: number;
    remaining: number;
    reset_at: number;
  };
  config?: Record<string, unknown>;
  instance_status?: Record<string, unknown>;
}

export interface MCPConnectorHealthResponse {
  name: string;
  status: 'healthy' | 'unhealthy' | 'error';
  success: boolean;
  errors: string[];
  warnings: string[];
  response_time_ms?: number;
  timestamp: string;
  details?: Record<string, unknown>;
}

export interface MCPHealthResponse {
  status: 'healthy' | 'degraded' | 'unhealthy';
  edition: string;
  connectors_checked: number;
  results: Record<string, { success: boolean; errors: string[] }>;
  timestamp: string;
}

export interface SyncHistoryItem {
  id: string;
  started_at: string;
  completed_at?: string;
  status: SyncStatus;
  records_processed: number;
  records_added: number;
  records_updated: number;
  records_failed: number;
  error_message?: string;
}

export interface SyncHistoryResponse {
  source_id: string;
  history: SyncHistoryItem[];
  total: number;
  page: number;
  page_size: number;
}

// =============================================================================
// Bulk Jobs Types (Task #80: Import/Export Data API)
// =============================================================================

export type BulkJobType = 'import' | 'export';
export type BulkJobSourceType = 'url' | 'file_upload' | 'portal_api' | 'search';
export type BulkJobStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';

export interface BulkImportRequest {
  source_type: BulkJobSourceType;
  config: Record<string, unknown>;
  source_name?: string;
}

export interface BulkExportRequest {
  format: string;
  source_type?: BulkJobSourceType;
  config: Record<string, unknown>;
  columns?: string[];
  include_header?: boolean;
}

export interface BulkJobResponse {
  id: string;
  job_type: BulkJobType;
  source_type: BulkJobSourceType;
  status: BulkJobStatus;
  records_total: number;
  records_processed: number;
  records_failed: number;
  progress_percent: number;
  result_url?: string;
  result_data?: Record<string, unknown>;
  error_message?: string;
  created_at: string;
  started_at?: string;
  completed_at?: string;
  expires_at?: string;
}

export interface BulkJobListResponse {
  jobs: BulkJobResponse[];
  total: number;
  page: number;
  page_size: number;
}

export interface BulkJobCreateResponse {
  id: string;
  job_type: BulkJobType;
  status: BulkJobStatus;
  message: string;
  created_at: string;
}

// =============================================================================
// Task #87: Per-Task Model Preferences Types
// =============================================================================

export type TaskType = 'chat' | 'search' | 'tools' | 'analysis' | 'embedding';

export interface FallbackChainItem {
  provider: string;
  model_name: string;
}

export interface TaskModelPreference {
  id: string;
  user_id: string;
  task_type: TaskType;
  provider: string;
  model_name: string;
  fallback_chain: FallbackChainItem[] | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TaskModelPreferenceCreate {
  task_type: TaskType;
  provider: string;
  model_name: string;
  fallback_chain?: FallbackChainItem[];
  is_active?: boolean;
}

export interface TaskModelPreferenceUpdate {
  provider?: string;
  model_name?: string;
  fallback_chain?: FallbackChainItem[];
  is_active?: boolean;
}

export interface TaskModelPreferenceListResponse {
  items: TaskModelPreference[];
  total: number;
}

export interface SystemDefaultModelPreference {
  task_type: TaskType;
  provider: string;
  model_name: string;
  description?: string;
  cost_per_1m_input_tokens?: number;
  cost_per_1m_output_tokens?: number;
}

export interface SystemDefaultsResponse {
  defaults: SystemDefaultModelPreference[];
  available_providers: string[];
  available_models: Record<string, string[]>;
}

export interface ModelCostEstimate {
  provider: string;
  model_name: string;
  input_cost_per_1m: number | null;
  output_cost_per_1m: number | null;
  estimated_tokens_per_request: number;
  estimated_cost_per_request: number | null;
}
