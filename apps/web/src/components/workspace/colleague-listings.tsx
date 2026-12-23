'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { SectionHeader } from '@/components/ui/page-header';
import { LoadingState } from '@/components/ui/states';
import { listColleagueProperties } from '@/lib/api';
import type {
  ColleagueProperty,
  ColleaguePropertyListResponse,
  ListingFilters as Filters,
} from '@/lib/types';

import { FailureNote, LoadFailure } from './failure';
import { ListingFilters } from './listing-filters';
import { ListingBrief } from './listing-line';

/** What the colleagues have, to read. Each listing says whose it is. */
export function ColleagueListings() {
  const t = useTranslations('workspace.agency.listings');
  const tListings = useTranslations('workspace.listings');
  const [listed, setListed] = useState<ColleaguePropertyListResponse | null>(null);
  const [filters, setFilters] = useState<Filters>({});
  const [failed, setFailed] = useState<unknown>(null);

  const load = useCallback(async (asked: Filters, after: ColleagueProperty[] = []) => {
    setFilters(asked);
    try {
      const page = await listColleagueProperties(asked, after.length);
      setListed({ ...page, items: [...after, ...page.items] });
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  useEffect(() => {
    void load({});
  }, [load]);

  return (
    <section className="mt-12 flex flex-col gap-4" aria-label={t('title')}>
      <SectionHeader title={t('title')} />
      {!listed ? (
        failed ? (
          <LoadFailure error={failed} onRetry={() => void load(filters)} />
        ) : (
          <LoadingState />
        )
      ) : !listed.cities.length ? (
        <p className="m-0 text-app text-muted-foreground">{t('empty')}</p>
      ) : (
        <>
          <ListingFilters
            id="colleague"
            cities={listed.cities}
            onSearch={(asked) => void load(asked)}
          />
          <FailureNote error={failed} />
          <p className="m-0 text-label text-muted-foreground" role="status">
            {listed.total ? tListings('found', { count: listed.total }) : tListings('nothingFound')}
          </p>
          {listed.items.length ? (
            <ul className="m-0 list-none border-t border-foreground p-0">
              {listed.items.map((listing) => (
                <li
                  key={listing.id}
                  className="border-b border-border py-3"
                  data-testid="colleague-listing"
                >
                  <ListingBrief
                    listing={listing}
                    annotation={[listing.agent_name || t('noName'), listing.reference]
                      .filter(Boolean)
                      .join(' · ')}
                  />
                </li>
              ))}
            </ul>
          ) : null}
          {listed.items.length < listed.total ? (
            <Button
              variant="outline"
              className="self-start"
              onClick={() => void load(filters, listed.items)}
            >
              {tListings('more', { count: listed.total - listed.items.length })}
            </Button>
          ) : null}
        </>
      )}
    </section>
  );
}
