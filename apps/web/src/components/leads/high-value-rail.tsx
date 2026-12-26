'use client';

import { useTranslations } from 'next-intl';

import { leadInterestParts } from '@/components/leads/lead-format';
import { OutboundLink } from '@/components/shell/outbound-link';
import { APP_SLOTS, withUtm } from '@/lib/utm';
import { extensions } from '@/extensions';
import { cn } from '@/lib/utils';
import type { LeadWithScore } from '@/lib/types';

/**
 * The rail beside the board: the leads worth the attention.
 *
 * A rail is a list read down a narrow column, so it is a ledger - a rule
 * under every row - and not a set of cards. The rows are the high-value
 * leads, ordered by the score, with the score in mono on the right.
 */

export interface HighValueRailProps {
  leads: LeadWithScore[];
  /** The score at which a lead counts as high-value. */
  threshold?: number;
  className?: string;
}

export function HighValueRail({ leads, threshold = 80, className }: HighValueRailProps) {
  const t = useTranslations('pages.leads.board.highValue');
  const tBoard = useTranslations('pages.leads.board');
  const tStatus = useTranslations('pages.leads.status');

  const ordered = [...leads]
    .filter((lead) => lead.current_score >= threshold)
    .sort((a, b) => b.current_score - a.current_score);

  return (
    <aside className={cn('flex flex-col gap-3', className)}>
      <div className="flex flex-col gap-1">
        <span className="text-app font-semibold text-foreground">{t('title')}</span>
        <span className="text-annot leading-4 text-muted-foreground">
          {t('hint', { threshold })}
        </span>
      </div>

      {ordered.length === 0 ? (
        <p className="border-t border-border py-3 text-annot leading-4 text-muted-foreground">
          {t('empty')}
        </p>
      ) : (
        <div className="border-t border-foreground">
          {ordered.map((lead) => {
            const { locations, budgetMax, source } = leadInterestParts(lead);
            const parts = [
              locations,
              budgetMax !== null ? tBoard('budgetMax', { amount: budgetMax }) : null,
              source,
            ].filter((part): part is string => Boolean(part));

            return (
              <div
                key={lead.id}
                data-testid="high-value-lead"
                className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-2 gap-y-1 border-b border-border py-2.5"
              >
                <span className="truncate text-label font-medium text-foreground">
                  {lead.name?.trim() || lead.email?.trim() || t('anonymous')}
                </span>
                <span className="font-mono text-label font-semibold text-foreground">
                  {lead.current_score}
                </span>
                <span className="col-span-1 truncate text-annot leading-4 text-muted-foreground">
                  {parts.length ? parts.join(' · ') : t('noInterest')}
                </span>
                <span className="col-span-1 text-annot leading-4 text-muted-foreground">
                  {tStatus(lead.status)}
                </span>
              </div>
            );
          })}
        </div>
      )}

      {/* What the hosted product adds. A distribution with a site of its own says that itself. */}
      {!extensions.site && (
        <p className="rounded-md bg-muted p-3 text-annot text-muted-foreground">
          {t('note')}{' '}
          <OutboundLink
            outboundTarget="propvectorai.com"
            campaign="propvector"
            slot={APP_SLOTS.leadsNote}
            href={withUtm('https://propvectorai.com/', {
              medium: 'app',
              campaign: 'propvector',
              content: APP_SLOTS.leadsNote,
            })}
            className="font-medium text-foreground hover:underline"
            target="_blank"
            rel="noreferrer"
          >
            {t('noteLink')}
          </OutboundLink>
        </p>
      )}
    </aside>
  );
}
