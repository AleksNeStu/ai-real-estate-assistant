/**
 * Chat, RAG and citation types.
 *
 * Part of the `@/lib/types` package.
 */

export interface ChatRequest {
  message: string;
  session_id?: string;
  stream?: boolean;
  include_intermediate_steps?: boolean;
  /** The visitor's choice of provider, one of `capabilities.llm.choices`. */
  provider?: string;
}

export interface ChatResponse {
  response: string;
  sources: Array<{
    content: string;
    metadata: Record<string, unknown>;
  }>;
  sources_truncated?: boolean;
  session_id?: string;
  intermediate_steps?: Array<Record<string, unknown>>;
  /** The free-tier provider that answered, when the cascade answered. */
  provider?: string;
}

/** A tool call the agent made. The stream carries it in its `meta` event. */
export interface ChatToolCall {
  name: string;
  args?: string;
  result?: string;
  sources?: Array<Record<string, unknown>>;
}

export interface RagUploadResponse {
  message: string;
  chunks_indexed: number;
  errors: string[];
}

export interface RagResetResponse {
  message: string;
  documents_removed: number;
  documents_remaining: number;
}

export interface RagQaRequest {
  question: string;
  top_k?: number;
  provider?: string;
  model?: string;
}

export interface RagQaCitation {
  source: string;
  chunk_index: number;
}

// ============================================================================
// TASK-065: Enhanced Citation Types
// ============================================================================

export type SourceType = 'pdf' | 'docx' | 'web' | 'database' | 'api' | 'unknown';

export type CitationConfidence = 'high' | 'medium' | 'low';

export interface EnhancedCitation {
  source?: string | null;
  chunk_index?: number | null;
  page_number?: number | null;
  paragraph_number?: number | null;
  source_type: SourceType;
  confidence: CitationConfidence;
  confidence_score: number;
  content_snippet?: string | null;
  source_url?: string | null;
  source_title?: string | null;
  citation_hash?: string | null;
  is_duplicate: boolean;
  validated: boolean;
}

export interface CitationStats {
  total: number;
  unique: number;
  duplicates: number;
  by_type: Record<string, number>;
  avg_confidence: number;
}

export interface RagQaResponse {
  answer: string;
  citations: EnhancedCitation[];
  citation_format?: string;
  citation_stats?: CitationStats | null;
  llm_used: boolean;
  provider: string | null;
  model: string | null;
}
