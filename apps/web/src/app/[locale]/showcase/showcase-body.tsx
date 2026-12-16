'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import { OutboundLink } from '@/components/shell/outbound-link';
import { APP_SLOTS, withUtm } from '@/lib/utm';
import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';

/**
 * The showcase body.
 *
 * The page it belongs to is the public face of the work, so it is written in
 * the same measure as the prototype: a 1040px page, a 280px column that
 * names the section and counts its entries, and the section itself on the
 * right. Every section opens with a 1px ink rule - the ledger rule - because
 * a section here is a row of a catalogue, not a card.
 *
 * The empty state is a dashed outline, not a panel: the section is waiting
 * for an entry, and the format below it says what an entry looks like. The
 * checkbox toggles that format for all three sections at once, because the
 * format is one format.
 */

const SECTION_FIELDS = {
  forks: [
    ['fieldProject', 'fieldProjectHint'],
    ['fieldWhatItDoes', 'fieldWhatItDoesHint'],
    ['fieldChanged', 'fieldChangedHint'],
  ],
  companies: [
    ['fieldOrganisation', 'fieldOrganisationHint'],
    ['fieldDeployment', 'fieldDeploymentHint'],
    ['fieldSince', 'fieldSinceHint'],
  ],
  quotes: [
    ['fieldQuote', 'fieldQuoteHint'],
    ['fieldPerson', 'fieldPersonHint'],
    ['fieldLink', 'fieldLinkHint'],
  ],
} as const;

const SECTIONS = [
  {
    id: 'forks',
    titleKey: 'forksTitle',
    emptyKey: 'forksEmpty',
    helperKey: 'forksEmptyHelper',
  },
  {
    id: 'companies',
    titleKey: 'companiesTitle',
    emptyKey: 'companiesEmpty',
    helperKey: 'companiesEmptyHelper',
  },
  {
    id: 'quotes',
    titleKey: 'quotesTitle',
    emptyKey: 'quotesEmpty',
    helperKey: 'quotesEmptyHelper',
  },
] as const;

export interface ShowcaseBodyProps {
  locale: string;
}

export function ShowcaseBody({ locale }: ShowcaseBodyProps) {
  const t = useTranslations('showcase');
  const [showFormat, setShowFormat] = useState(false);

  return (
    <div className={cn(pageShellClass('page', true), 'gap-8')}>
      <PageHeader
        title={t('heroTitle')}
        description={t('heroSubtitle')}
        actions={
        <label className="flex cursor-pointer items-center gap-2 text-label text-muted-foreground">
          <input
            type="checkbox"
            checked={showFormat}
            onChange={(event) => setShowFormat(event.target.checked)}
            className="size-3.5 accent-action"
            aria-label={t('showFormat')}
          />
          {t('showFormat')}
        </label>
        }
      />

      {SECTIONS.map((section) => (
        <section
          key={section.id}
          className="grid gap-8 border-t border-foreground pt-4 sm:grid-cols-[280px_minmax(0,1fr)]"
        >
          <div className="flex flex-col gap-1">
            <h2 className="text-lede font-semibold text-foreground">{t(section.titleKey)}</h2>
            <MonoAnnotation>{t('entries', { count: 0 })}</MonoAnnotation>
          </div>

          <div className="flex flex-col gap-3">
            <div className="flex flex-col gap-1.5 rounded-lg border border-dashed border-border p-5">
              <span className="font-medium text-foreground">{t(section.emptyKey)}</span>
              <span className="text-app leading-5 text-muted-foreground">
                {t(section.helperKey)}
              </span>
            </div>

            {showFormat ? (
              <div className="grid gap-px overflow-hidden rounded-lg border border-border bg-border sm:grid-cols-3">
                {SECTION_FIELDS[section.id].map(([key, hint]) => (
                  <div
                    key={key}
                    className="flex flex-col gap-0.5 bg-background px-3 py-2.5"
                  >
                    <span className="font-mono text-annot font-medium text-foreground">
                      {t(key)}
                    </span>
                    <span className="text-annot leading-4 text-muted-foreground">
                      {t(hint)}
                    </span>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        </section>
      ))}

      <Card className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-col gap-1">
          <span className="font-semibold text-foreground">{t('ctaTitle')}</span>
          <span className="text-app leading-5 text-muted-foreground">{t('ctaSubtitle')}</span>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Button asChild size="sm" className="px-4">
            <Link href={`/${locale}/search`}>{t('ctaTryDemo')}</Link>
          </Button>
          <Button asChild variant="outline" size="sm" className="px-4">
          <OutboundLink
            outboundTarget="github.com"
            campaign="oss"
            slot={APP_SLOTS.showcaseStar}
            href={withUtm('https://github.com/AleksNeStu/ai-real-estate-assistant', {
              medium: 'app',
              campaign: 'oss',
              content: APP_SLOTS.showcaseStar,
            })}
            target="_blank"
            rel="noopener noreferrer"
          >
            {t('ctaStar')}
          </OutboundLink>
          </Button>
        </div>
      </Card>
    </div>
  );
}
