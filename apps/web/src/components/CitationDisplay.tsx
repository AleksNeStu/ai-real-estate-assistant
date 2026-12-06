'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import type { CitationConfidence, CitationStats, EnhancedCitation, SourceType } from '@/lib/types';

/**
 * A citation as the list draws it. A source that carries no confidence is
 * drawn without one - the list never shows a confidence nobody measured.
 */
export type DisplayCitation = Omit<EnhancedCitation, 'confidence' | 'confidence_score'> & {
  confidence?: CitationConfidence;
  confidence_score?: number;
};

interface CitationDisplayProps {
  citations: DisplayCitation[];
  stats?: CitationStats | null;
  truncated?: boolean;
  defaultExpanded?: boolean;
}

// Source type icons and colors. The label is not stored here — it comes from
// the catalogue (`chat.sources.types.<type>`) and is passed to the icon.
const SOURCE_TYPE_CONFIG: Record<SourceType, { icon: string; color: string }> = {
  pdf: { icon: '📄', color: 'text-destructive' },
  docx: { icon: '📝', color: 'text-info' },
  web: { icon: '🌐', color: 'text-success' },
  database: { icon: '🗄️', color: 'text-critical' },
  api: { icon: '🔌', color: 'text-caution' },
  unknown: { icon: '📎', color: 'text-muted-foreground' },
};

// Confidence colors
const CONFIDENCE_COLORS: Record<CitationConfidence, string> = {
  high: 'bg-success/15 text-success border-success/30',
  medium: 'bg-warning/15 text-warning border-warning/30',
  low: 'bg-destructive/15 text-destructive border-destructive/30',
};

function SourceTypeIcon({ type, label }: { type: SourceType; label: string }) {
  const config = SOURCE_TYPE_CONFIG[type] || SOURCE_TYPE_CONFIG.unknown;
  return (
    <span className={config.color} title={label} aria-hidden="true">
      {config.icon}
    </span>
  );
}

function ConfidenceBadge({
  confidence,
  score,
  t,
}: {
  confidence: CitationConfidence;
  score?: number;
  t: (key: string, params?: Record<string, string | number | Date>) => string;
}) {
  const colorClass = CONFIDENCE_COLORS[confidence];
  return (
    <span
      className={`inline-flex items-center rounded-sm border px-2 py-0.5 text-annot font-medium ${colorClass}`}
      title={
        typeof score === 'number'
          ? t('confidenceScore', { score: (score * 100).toFixed(0) })
          : undefined
      }
    >
      {t('confidenceLevels.' + confidence)}
    </span>
  );
}

function SingleCitation({ citation, index }: { citation: DisplayCitation; index: number }) {
  const t = useTranslations('chat.sources');
  const [expanded, setExpanded] = useState(false);

  const title = citation.source_title || citation.source || `${t('source')} ${index + 1}`;
  const hasSnippet = citation.content_snippet && citation.content_snippet.length > 0;
  const snippetLength = citation.content_snippet?.length || 0;

  return (
    <li className="space-y-1 py-2 border-b border-border last:border-b-0">
      {/* Header row */}
      <div className="flex items-start gap-2">
        <span className="mt-0.5 font-mono text-annot text-muted-foreground">[{index + 1}]</span>
        <div className="flex-1 min-w-0">
          {/* Title and type */}
          <div className="flex items-center gap-2 flex-wrap">
            <SourceTypeIcon
              type={citation.source_type}
              label={t('types.' + citation.source_type)}
            />
            <span className="sr-only">{t('types.' + citation.source_type)}:</span>
            <span className="text-app font-medium break-words">{title}</span>
            {citation.is_duplicate && (
              <span className="text-annot text-muted-foreground">({t('duplicate')})</span>
            )}
            {citation.validated && (
              <span className="text-annot text-success" title={t('validated')}>
                <span aria-hidden="true">✓</span>
                <span className="sr-only">{t('validated')}</span>
              </span>
            )}
          </div>

          {/* Confidence and metadata */}
          <div className="flex items-center gap-2 mt-1 flex-wrap">
            {citation.confidence ? (
              <ConfidenceBadge
                confidence={citation.confidence}
                score={citation.confidence_score}
                t={t}
              />
            ) : null}
            {citation.page_number && (
              <span className="text-annot text-muted-foreground">
                {t('page', { page: citation.page_number })}
              </span>
            )}
            {citation.chunk_index !== undefined && citation.chunk_index !== null && (
              <span className="text-annot text-muted-foreground">
                {t('chunk', { index: citation.chunk_index })}
              </span>
            )}
          </div>

          {/* Source URL for web sources */}
          {citation.source_url && (
            <a
              href={citation.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-annot text-info hover:underline mt-1 block truncate"
            >
              {citation.source_url}
            </a>
          )}
        </div>
      </div>

      {/* Content snippet */}
      {hasSnippet && (
        <div className="ml-6 mt-2">
          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            className="flex items-center gap-1 rounded-sm text-annot text-muted-foreground hover:text-foreground/70 focus-visible:outline-none focus-visible:outline-2 focus-visible:outline-ring/50"
            aria-expanded={expanded}
          >
            <span aria-hidden="true">{expanded ? '▼' : '▶'}</span>
            {expanded ? t('hideSnippet') : t('showSnippet')}
            {snippetLength > 200 && t('snippetLength', { chars: snippetLength })}
          </button>
          {expanded && (
            <div className="mt-1 text-annot text-muted-foreground bg-background rounded p-2 font-mono break-words">
              {citation.content_snippet}
            </div>
          )}
        </div>
      )}
    </li>
  );
}

function CitationSummary({ stats }: { stats: CitationStats }) {
  const t = useTranslations('chat.sources');
  return (
    <div className="flex flex-wrap gap-3 text-annot text-muted-foreground mb-2">
      <span>{t('summary.total', { count: stats.total })}</span>
      <span>{t('summary.unique', { count: stats.unique })}</span>
      {stats.duplicates > 0 && (
        <span className="text-muted-foreground">
          {t('summary.duplicates', { count: stats.duplicates })}
        </span>
      )}
      <span>{t('summary.avgConfidence', { score: (stats.avg_confidence * 100).toFixed(0) })}</span>
      {Object.entries(stats.by_type).map(([type, count]) => (
        <span key={type} className="text-muted-foreground">
          {t('types.' + type)}: <strong>{count}</strong>
        </span>
      ))}
    </div>
  );
}

export function CitationDisplay({
  citations,
  stats,
  truncated = false,
  defaultExpanded = false,
}: CitationDisplayProps) {
  const t = useTranslations('chat.sources');
  const [isOpen, setIsOpen] = useState(defaultExpanded);

  if (!citations || citations.length === 0) {
    return null;
  }

  return (
    <details
      className="rounded-md border border-border bg-muted/30 px-3 py-2 text-annot"
      open={isOpen}
      onToggle={() => setIsOpen(!isOpen)}
    >
      <summary className="cursor-pointer select-none font-medium flex items-center gap-2">
        <span>{t('titleWithCount', { count: citations.length })}</span>
        {truncated && <span className="text-muted-foreground">({t('truncated')})</span>}
      </summary>

      {/* Stats summary */}
      {stats && <CitationSummary stats={stats} />}

      {/* Citation list */}
      <ol className="mt-2 list-none pl-0 space-y-0">
        {citations.map((citation, i) => (
          <SingleCitation
            key={citation.citation_hash || `${citation.source}-${i}`}
            citation={citation}
            index={i}
          />
        ))}
      </ol>
    </details>
  );
}

export default CitationDisplay;
