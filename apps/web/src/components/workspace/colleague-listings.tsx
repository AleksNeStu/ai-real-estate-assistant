'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { SectionHeader } from '@/components/ui/page-header';
import { LoadingState } from '@/components/ui/states';
import { listColleagueProperties } from '@/lib/api';
import type { ColleagueProperty, ColleaguePropertyListResponse } from '@/lib/types';

import { FailureNote, LoadFailure } from './failure';
import { useListingWords } from './listing-line';
import { ListingSearch } from './listing-search';

/** What the colleagues have, to read. Each listing says whose it is. */
export function ColleagueListings() {
  const t = useTranslations('workspace.agency.listings');
  const tListings = useTranslations('workspace.listings');
  const words = useListingWords();
  const [listed, setListed] = useState<ColleaguePropertyListResponse | null>(null);
  const [query, setQuery] = useState('');
  const [failed, setFailed] = useState<unknown>(null);

  const load = useCallback(async (search: string, after: ColleagueProperty[] = []) => {
    setQuery(search);
    try {
      const page = await listColleagueProperties(search, after.length);
      setListed({ items: [...after, ...page.items], total: page.total });
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  useEffect(() => {
    void load('');
  }, [load]);

  return (
    <section className="mt-12 flex flex-col gap-4" aria-label={t('title')}>
      <SectionHeader title={t('title')} />
      {!listed ? (
        failed ? (
          <LoadFailure error={failed} onRetry={() => void load(query)} />
        ) : (
          <LoadingState />
        )
      ) : !listed.total && !query ? (
        <p className="m-0 text-app text-muted-foreground">{t('empty')}</p>
      ) : (
        <>
          <ListingSearch id="colleague-search" onSearch={(typed) => void load(typed)} />
          <FailureNote error={failed} />
          {listed.items.length ? (
            <ul className="m-0 list-none border-t border-foreground p-0">
              {listed.items.map((listing) => (
                <li
                  key={listing.id}
                  className="flex flex-col gap-0.5 border-b border-border py-3"
                  data-testid="colleague-listing"
                >
                  <span className="break-words text-app font-medium text-foreground">
                    {words.title(listing)}
                  </span>
                  <span className="font-mono text-app text-foreground">{words.price(listing)}</span>
                  <span className="break-words text-label text-muted-foreground">
                    {[words.place(listing), words.facts(listing)].filter(Boolean).join(' · ')}
                  </span>
                  <MonoAnnotation className="break-words">
                    {[listing.agent_name || t('noName'), listing.reference]
                      .filter(Boolean)
                      .join(' · ')}
                  </MonoAnnotation>
                </li>
              ))}
            </ul>
          ) : (
            <p className="m-0 text-app text-muted-foreground" role="status">
              {tListings('nothingFound')}
            </p>
          )}
          {listed.items.length < listed.total ? (
            <Button
              variant="outline"
              className="self-start"
              onClick={() => void load(query, listed.items)}
            >
              {tListings('more', { count: listed.total - listed.items.length })}
            </Button>
          ) : null}
        </>
      )}
    </section>
  );
}
