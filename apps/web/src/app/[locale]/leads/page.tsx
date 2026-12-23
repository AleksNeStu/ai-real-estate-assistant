'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';

import { AccountGate } from '@/components/shell/gate';
import { AgentInbox } from '@/components/leads/agent-inbox';
import { HighValueRail } from '@/components/leads/high-value-rail';
import { LeadBoard } from '@/components/leads/lead-board';
import { LeadFunnel, LeadFunnelNote, buildFunnelStages } from '@/components/leads/lead-funnel';
import { HIGH_VALUE_THRESHOLD } from '@/components/leads/lead-format';
import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import { ErrorState } from '@/components/ui/states';
import { useAuth } from '@/contexts/AuthContext';
import { useAgency } from '@/hooks/useAgency';
import {
  exportLeads,
  getHighValueLeads,
  getLeads,
  getScoringStatistics,
  recalculateScores,
  updateLeadStatus,
} from '@/lib/api';
import { isOperator } from '@/lib/roles';
import type { LeadStatus, LeadWithScore, ScoringStatistics } from '@/lib/types';
import { pageShellClass } from '@/components/ui/page-shell';

/**
 * The leads board.
 *
 * The board answers one question - where does the pipeline stand - so it
 * opens with the funnel, carries the leads in five columns, and keeps the
 * high-value ones in the rail beside them. The CSV export is the way out:
 * the board is for reading, the file is for working.
 */

/** How many leads the board asks for in one page - the API's own maximum. */
const BOARD_PAGE_SIZE = 100;

/** How many pages the board walks before it stops and says so. */
const BOARD_MAX_PAGES = 10;

export default function LeadsPage() {
  const t = useTranslations('pages.leads');
  const tBoard = useTranslations('pages.leads.board');
  const tCommon = useTranslations('common');
  const { user } = useAuth();
  // The scores are counted for every lead at once, so they belong to whoever
  // runs the deployment. An agent has the leads that were given to them.
  const operator = isOperator(user);
  const { looksOn } = useAgency();

  const [leads, setLeads] = useState<LeadWithScore[]>([]);
  const [total, setTotal] = useState(0);
  const [highValueLeads, setHighValueLeads] = useState<LeadWithScore[]>([]);
  const [statistics, setStatistics] = useState<ScoringStatistics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [recalculating, setRecalculating] = useState(false);
  const [exported, setExported] = useState<string | null>(null);
  const [refused, setRefused] = useState<string | null>(null);
  const [now, setNow] = useState<number | null>(null);

  const loadLeads = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const [firstPage, highValueResponse] = await Promise.all([
        getLeads({ page: 1, page_size: BOARD_PAGE_SIZE, sort_by: 'score', sort_order: 'desc' }),
        getHighValueLeads(HIGH_VALUE_THRESHOLD, 10),
      ]);

      // The API serves one page at a time, so the board walks the rest of
      // the pages itself - the funnel is only true if it sees every lead.
      const pageCount = Math.min(firstPage.total_pages, BOARD_MAX_PAGES);
      const restPages = await Promise.all(
        Array.from({ length: Math.max(0, pageCount - 1) }, (_, index) =>
          getLeads({
            page: index + 2,
            page_size: BOARD_PAGE_SIZE,
            sort_by: 'score',
            sort_order: 'desc',
          }),
        ),
      );

      setLeads([firstPage, ...restPages].flatMap((page) => page.items));
      setTotal(firstPage.total);
      setHighValueLeads(highValueResponse);

      // The board does not need the statistics, so they are fetched on their
      // own and their absence is not an error.
      if (operator) {
        getScoringStatistics()
          .then(setStatistics)
          .catch(() => setStatistics(null));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t('errors.load'));
    } finally {
      setLoading(false);
    }
  }, [t, operator]);

  useEffect(() => {
    loadLeads();
  }, [loadLeads]);

  // The reference point for "how long ago" lives in state, so the rendering
  // stays pure and the clock only moves once a minute.
  useEffect(() => {
    const update = () => setNow(Date.now());
    update();
    const interval = setInterval(update, 60000);
    return () => clearInterval(interval);
  }, []);

  const handleAdvance = useCallback(async (lead: LeadWithScore, status: LeadStatus) => {
    setRefused(null);
    try {
      await updateLeadStatus(lead.id, status);
      setLeads((previous) =>
        previous.map((item) => (item.id === lead.id ? { ...item, status } : item))
      );
    } catch (err) {
      console.error(t('errors.updateStatus'), err);
      setRefused(t('errors.updateStatus'));
    }
  }, [t]);

  const handleRecalculateScores = useCallback(async () => {
    setRefused(null);
    try {
      setRecalculating(true);
      await recalculateScores();
      await loadLeads();
    } catch (err) {
      console.error(t('errors.recalculate'), err);
      setRefused(t('errors.recalculate'));
    } finally {
      setRecalculating(false);
    }
  }, [loadLeads, t]);

  const handleExport = useCallback(async () => {
    setRefused(null);
    try {
      const blob = await exportLeads();
      const url = window.URL.createObjectURL(blob);
      const file = `leads-${new Date().toISOString().split('T')[0]}.csv`;
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = file;
      anchor.click();
      window.URL.revokeObjectURL(url);
      setExported(tBoard('exported', { file, count: total || leads.length }));
    } catch (err) {
      console.error(t('errors.export'), err);
      setRefused(t('errors.export'));
    }
  }, [leads.length, t, tBoard, total]);

  const stages = useMemo(() => buildFunnelStages(leads), [leads]);

  if (error) {
    return (
      <div className={pageShellClass('page', true)}>
        <PageHeader title={tBoard('title')} description={tBoard('description')} />
        <ErrorState title={error} onRetry={loadLeads} retryLabel={tCommon('tryAgain')} />
      </div>
    );
  }

  return (
    <AccountGate route="leads">
      <div className="flex flex-col gap-5 px-6 py-6">
        <PageHeader
          title={tBoard('title')}
          description={tBoard('description')}
          actions={
            <>
              {exported ? <MonoAnnotation>{exported}</MonoAnnotation> : null}
              {operator ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleRecalculateScores}
                  disabled={recalculating}
                >
                  {recalculating ? tBoard('recalculating') : tBoard('recalculate')}
                </Button>
              ) : null}
              <Button type="button" variant="outline" size="sm" onClick={handleExport}>
                {tBoard('export')}
              </Button>
            </>
          }
        />

        {refused ? (
          <p role="alert" className="m-0 text-app text-destructive">
            {refused}
          </p>
        ) : null}

        <AgentInbox looksOn={looksOn} />

        {statistics ? (
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
            <MonoAnnotation>
              {tBoard('totalLeads', { count: statistics.total_leads })}
            </MonoAnnotation>
            <MonoAnnotation>
              {tBoard('newLast24h', { count: statistics.new_leads_24h })}
            </MonoAnnotation>
            <MonoAnnotation>
              {tBoard('averageScore', { value: statistics.avg_score.toFixed(1) })}
            </MonoAnnotation>
            <MonoAnnotation>
              {tBoard('conversionRate', { value: statistics.conversion_rate.toFixed(1) })}
            </MonoAnnotation>
          </div>
        ) : null}

        <LeadFunnel stages={stages} />

        <div className="flex items-center justify-between gap-4">
          <LeadFunnelNote shown={leads.length} total={total} />
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
          <LeadBoard
            leads={loading ? [] : leads}
            onAdvance={looksOn ? undefined : handleAdvance}
            now={now}
          />
          <HighValueRail leads={highValueLeads} threshold={HIGH_VALUE_THRESHOLD} />
        </div>
      </div>
    </AccountGate>
  );
}
