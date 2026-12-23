'use client';

import { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { SectionHeader } from '@/components/ui/page-header';
import { LoadingState } from '@/components/ui/states';
import { createShortlist, getClientMatches } from '@/lib/api';
import { formatPrice, resolveLocale } from '@/lib/format';
import type { Client, ClientMatch, ClientMatches, ClientWants, MatchMiss } from '@/lib/types';
import { cn } from '@/lib/utils';

import { FailureNote, LoadFailure } from './failure';
import { ListingBrief, useListingWords } from './listing-line';

/** What a client looks for, in one paragraph. */
function useWantsInWords() {
  const t = useTranslations('workspace.wants');
  const tFields = useTranslations('workspace.fields');
  const locale = useLocale();
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 1 });
  const span = (low?: number | null, high?: number | null) =>
    low && high
      ? `${number.format(low)}–${number.format(high)}`
      : low
        ? t('from', { value: number.format(low) })
        : high
          ? t('upTo', { value: number.format(high) })
          : null;

  return (wants: ClientWants): [string, string][] => {
    const area = span(wants.min_area, wants.max_area);
    const lines: [string, string | null][] = [
      [
        tFields('listing_type'),
        [
          tFields(`kinds.${wants.listing_type}`),
          ...wants.property_types.map((type) => tFields(`types.${type}`)),
        ].join(', '),
      ],
      [t('cities'), wants.cities.join(', ')],
      [t('max_price'), wants.max_price ? formatPrice(wants.max_price, wants.currency, locale) : null],
      [tFields('area_sqm'), area],
      [tFields('rooms'), span(wants.min_rooms, wants.max_rooms)],
      [t('must'), wants.must.map((name) => tFields(name)).join(', ')],
      [t('not_districts'), wants.not_districts.join(', ')],
      [t('districts'), wants.districts.join(', ')],
      [t('nice'), wants.nice.map((name) => tFields(name)).join(', ')],
    ];
    return lines.filter((line): line is [string, string] => Boolean(line[1]));
  };
}

/** What fits a client, with why, and a shortlist of it in one press. */
export function Matches({
  client,
  looksOn,
  onAsk,
}: {
  client: Client;
  looksOn: boolean;
  /** Open the form of what they look for. */
  onAsk: () => void;
}) {
  const t = useTranslations('workspace.matches');
  const tWants = useTranslations('workspace.wants');
  const tShortlists = useTranslations('workspace.shortlists');
  const locale = useLocale();
  const router = useRouter();
  const inWords = useWantsInWords();
  const [found, setFound] = useState<ClientMatches | null>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const { id, wants } = client;

  const load = useCallback(async () => {
    try {
      setFound(await getClientMatches(id));
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, [id]);

  // `wants` is a new object each time the card is read, so a change is looked up at once.
  useEffect(() => {
    if (wants) void load();
  }, [wants, load]);

  const toggle = (key: string) =>
    setChosen((now) => (now.includes(key) ? now.filter((other) => other !== key) : [...now, key]));

  const make = async () => {
    setBusy(true);
    setFailed(null);
    try {
      const made = await createShortlist({ name: client.name, property_ids: chosen, client_id: id });
      router.push(`/${locale}/workspace/shortlists/${made.id}`);
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  const list = (items: ClientMatch[], near = false) => (
    <ul className="m-0 list-none border-t border-foreground p-0">
      {items.map((match) => (
        <Line
          key={match.property.id}
          match={match}
          near={near}
          chosen={looksOn ? undefined : chosen.includes(match.property.id)}
          onToggle={() => toggle(match.property.id)}
        />
      ))}
    </ul>
  );

  return (
    <section className="mt-10 flex flex-col gap-4" aria-label={tWants('section')}>
      <SectionHeader
        title={tWants('section')}
        actions={
          looksOn ? undefined : (
            <Button
              variant="outline"
              onClick={onAsk}
              aria-label={wants ? `${tWants('change')}: ${tWants('section')}` : undefined}
            >
              {wants ? tWants('change') : tWants('ask')}
            </Button>
          )
        }
      />
      {!wants ? (
        <p className="m-0 text-app text-muted-foreground">{tWants('nothing')}</p>
      ) : (
        <>
          <dl className="m-0 grid gap-x-4 gap-y-1 text-app sm:grid-cols-[auto_minmax(0,1fr)]">
            {inWords(wants).map(([name, value]) => (
              <div key={name} className="contents">
                <dt className="text-muted-foreground">{name}</dt>
                <dd className="m-0 break-words text-foreground">{value}</dd>
              </div>
            ))}
          </dl>
          {!found ? (
            failed ? (
              <LoadFailure error={failed} onRetry={() => void load()} />
            ) : (
              <LoadingState />
            )
          ) : (
            <>
              <div role="status">
                <h3 className="m-0 mt-2 text-body font-semibold text-foreground">
                  {found.matches_total
                    ? t('found', { count: found.matches_total })
                    : t('nothingFits')}
                </h3>
              </div>
              {found.matches.length ? list(found.matches) : null}
              {found.near.length ? (
                <>
                  <h3 className="m-0 mt-2 text-body font-semibold text-foreground">
                    {t('near', { count: found.near_total })}
                  </h3>
                  <p className="m-0 text-label text-muted-foreground">{t('nearHint')}</p>
                  {list(found.near, true)}
                </>
              ) : null}
              <FailureNote error={failed} />
              {chosen.length && !looksOn ? (
                <div className="sticky bottom-0 flex flex-wrap items-center justify-between gap-3 border-t border-foreground bg-background py-3">
                  <span className="text-app text-foreground" role="status">
                    {tShortlists('chosen', { count: chosen.length })}
                  </span>
                  <Button onClick={make} disabled={busy}>
                    {tShortlists('create')}
                  </Button>
                </div>
              ) : null}
            </>
          )}
        </>
      )}
    </section>
  );
}

function Line({
  match: { property, fits, wishes, misses, sent, liked },
  near,
  chosen,
  onToggle,
}: {
  match: ClientMatch;
  near: boolean;
  /** Left out for whoever only looks on. */
  chosen?: boolean;
  onToggle: () => void;
}) {
  const t = useTranslations('workspace.matches');
  const tFields = useTranslations('workspace.fields');
  const words = useListingWords();
  const locale = useLocale();
  const picks = chosen !== undefined;
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 1 });

  const missed = ({ fact, why, by }: MatchMiss) => {
    const name = tFields(fact);
    if (why === 'unstated') return t('unstated', { fact: name });
    if (why === 'currency') return t('currency');
    if (why === 'no') return t('no', { fact: name });
    const much = fact === 'price' ? words.money(by ?? 0, property) : number.format(by ?? 0);
    return t(why, { fact: name, by: much });
  };

  return (
    <li
      className={cn(
        'grid items-start gap-3 border-b border-border py-3',
        picks && 'grid-cols-[auto_minmax(0,1fr)]'
      )}
      data-testid={near ? 'near-match' : 'match'}
    >
      {picks ? (
        <input
          type="checkbox"
          id={`match-${property.id}`}
          checked={chosen}
          onChange={onToggle}
          className="mt-0.5 size-6 shrink-0 accent-[hsl(var(--action))]"
        />
      ) : null}
      <div className="flex min-w-0 flex-col gap-1">
        <ListingBrief
          listing={property}
          name={
            picks ? (
              <label htmlFor={`match-${property.id}`}>{words.title(property)}</label>
            ) : undefined
          }
          annotation={property.agent_name || undefined}
        />
        {misses.length ? (
          <span className="text-label font-medium text-warning">
            {misses.map(missed).join(' · ')}
          </span>
        ) : null}
        {fits.length ? (
          <span className="text-label text-muted-foreground">
            {t('fits', { facts: fits.map((fact) => tFields(fact)).join(', ') })}
          </span>
        ) : null}
        {wishes.length ? (
          <span className="text-label text-success">
            {t('wishes', { facts: wishes.map((fact) => tFields(fact)).join(', ') })}
          </span>
        ) : null}
        {liked || sent ? (
          <span className="text-label font-medium text-foreground">
            {liked ? t('liked') : t('sent')}
          </span>
        ) : null}
      </div>
    </li>
  );
}
