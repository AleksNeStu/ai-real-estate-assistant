'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { useTranslations } from 'next-intl';

import { buildHeaders, getApiUrl } from '@/lib/api/client';
import {
  formatMapPinPrice,
  formatPrice,
  isRentalListing,
  priceCurrency,
  resolveLocale,
} from '@/lib/format';
import { calculateMortgage } from '@/lib/mortgage';
import type { Property, SearchParsed, SearchResponse } from '@/lib/types';
import { LANDING_SLOTS, withSlot } from '@/lib/utm';

/**
 * The map is Leaflet, and Leaflet is a browser library: it is loaded only in
 * the browser, after the page has painted. Until it arrives the lattice
 * below is what the panel shows, so the panel is never empty.
 */
const HeroMap = dynamic(() => import('@/components/landing/hero-map'), {
  ssr: false,
  loading: () => null,
});

/**
 * The instrument of the hero: the demo, running.
 *
 * It asks the live catalogue the demo question and shows what came back -
 * the count, the pins on the map, three priced rows. Nothing here is a
 * picture of the product; it is the product, with the demo catalogue and no
 * keys.
 */

interface InstrumentState {
  count: number;
  results: Property[];
  parsed: SearchParsed | null;
}

const FALLBACK: InstrumentState = { count: 0, results: [], parsed: null };

/** The filters the instrument sends with the demo question. */
const SENT_FILTERS = { city: 'Kraków', max_price: 500000 } as const;

/**
 * The assumptions of the monthly estimate - the same ones the property
 * page's MortgageEstimate states in its tooltip, so the two never disagree.
 */
const ESTIMATE = { downPaymentPercent: 20, loanYears: 30, interestRate: 6.5 } as const;

export function HeroInstrument({ query, locale }: { query: string; locale: string }) {
  const t = useTranslations('landing');
  const tSearch = useTranslations('search');
  const tCard = useTranslations('property.card');
  const tProperty = useTranslations('property');
  const [state, setState] = useState<InstrumentState>(FALLBACK);
  const [status, setStatus] = useState<'loading' | 'ready' | 'failed'>('loading');

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const response = await fetch(`${getApiUrl()}/search`, {
          method: 'POST',
          headers: buildHeaders(),
          body: JSON.stringify({ query, limit: 6, filters: SENT_FILTERS }),
        });
        if (!response.ok) throw new Error(`search failed: ${response.status}`);
        const data = (await response.json()) as SearchResponse;
        if (cancelled) return;
        setState({
          count: data.count ?? data.results?.length ?? 0,
          results: (data.results ?? []).slice(0, 3).map((item) => item.property),
          parsed: data.parsed ?? null,
        });
        setStatus('ready');
      } catch {
        if (!cancelled) setStatus('failed');
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [query]);

  const money = useCallback(
    (value: number, currency?: string | null) =>
      formatPrice(value, priceCurrency(currency), locale),
    [locale]
  );

  /**
   * The chips say only what was applied: the server's own reading of the
   * sentence when it reports one, otherwise the filters this panel sent.
   * Nothing the request did not carry is drawn as if it had been parsed.
   */
  const chips = useMemo(() => {
    const parsed = state.parsed;
    const city = parsed?.city ?? SENT_FILTERS.city;
    const maxPrice = parsed ? parsed.max_price : SENT_FILTERS.max_price;
    const list: string[] = [];
    if (city) list.push(tSearch('parsed.city', { value: city }));
    if (parsed?.min_price)
      list.push(tSearch('parsed.minPrice', { value: money(parsed.min_price) }));
    if (maxPrice) list.push(tSearch('parsed.maxPrice', { value: money(maxPrice) }));
    if (parsed?.rooms) list.push(tSearch('parsed.rooms', { value: parsed.rooms }));
    if (parsed?.property_type) list.push(tSearch('parsed.type', { value: parsed.property_type }));
    if (parsed?.listing_type) {
      list.push(
        tSearch('parsed.listing', {
          value: parsed.listing_type === 'rent' ? tCard('rentTag') : tCard('saleTag'),
        })
      );
    }
    return list;
  }, [state.parsed, tSearch, tCard, money]);

  const points = useMemo(
    () =>
      state.results
        .filter((property) => property.latitude && property.longitude)
        .map((property) => {
          const currency = priceCurrency(property.currency);
          return {
            id: property.id ?? `${property.city}-${property.price}`,
            lat: property.latitude as number,
            lon: property.longitude as number,
            price: property.price,
            currency,
            label:
              isRentalListing(property) && typeof property.price === 'number'
                ? tCard('perMonth', { price: formatMapPinPrice(property.price, currency, locale) })
                : undefined,
          };
        }),
    [state.results, tCard, locale]
  );

  const blank =
    status === 'failed'
      ? t('hero.instrumentFailed')
      : status === 'ready' && state.results.length === 0
        ? t('hero.instrumentEmpty')
        : null;

  return (
    <div className="flex flex-col overflow-hidden rounded-xl border border-border">
      <div className="flex flex-wrap items-center gap-1.5 border-b border-border px-3.5 py-2.5 text-annot">
        <span className="mr-0.5 text-muted-foreground">{t('hero.instrumentParsed')}</span>
        {chips.map((chip) => (
          <span key={chip} className="rounded-sm bg-muted px-1.75 py-px font-mono">
            {chip}
          </span>
        ))}
        {state.count > 0 ? (
          <span className="ml-auto font-mono text-muted-foreground">
            {state.count > state.results.length
              ? t('hero.matchesShown', { shown: state.results.length, count: state.count })
              : t('hero.matches', { count: state.count })}
          </span>
        ) : null}
      </div>

      <div className="relative h-72.5 border-b border-border bg-muted/40">
        <svg className="absolute inset-0 h-full w-full" aria-hidden="true">
          <defs>
            <pattern id="hero-grid" width="40" height="40" patternUnits="userSpaceOnUse">
              <path
                d="M 40 0 L 0 0 0 40"
                fill="none"
                stroke="currentColor"
                strokeWidth="1"
                className="text-border"
              />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#hero-grid)" />
        </svg>

        {points.length > 0 && (
          <HeroMap points={points} className="absolute inset-0 z-10 h-full w-full" />
        )}

        {state.results.length === 0 ? (
          <span
            className="absolute inset-0 flex items-center justify-center px-6 text-center text-app text-muted-foreground"
            role={status === 'failed' ? 'alert' : 'status'}
            data-testid="instrument-state"
          >
            {blank ?? '…'}
          </span>
        ) : null}
      </div>

      <div>
        {state.results.map((property) => {
          const currency = priceCurrency(property.currency);
          const rent = isRentalListing(property);
          const amount = typeof property.price === 'number' ? money(property.price, currency) : '';
          const place = property.district ?? property.city ?? '';
          const facts = [
            property.rooms ? t('hero.instrumentRooms', { rooms: property.rooms }) : null,
            property.area_sqm ? t('hero.instrumentArea', { area: property.area_sqm }) : null,
          ].filter(Boolean);
          const estimate =
            !rent && property.price && property.price > 0
              ? calculateMortgage({ propertyPrice: property.price, ...ESTIMATE }).monthlyPayment
              : null;
          return (
            <div
              key={property.id ?? `${property.city}-${property.price}`}
              data-testid="instrument-row"
              className="grid grid-cols-[minmax(96px,auto)_minmax(0,1fr)] items-baseline gap-3 border-b border-border px-3.5 py-2.5 text-left sm:grid-cols-[minmax(96px,auto)_minmax(0,1fr)_92px_92px]"
            >
              <span className="font-mono text-app font-semibold">
                {amount ? (rent ? tCard('perMonth', { price: amount }) : amount) : '—'}
              </span>
              <span className="text-app">
                {[facts.join(', '), place].filter(Boolean).join(' · ')}
              </span>
              {/* The two derived numbers sit on their own row at the phone
                  width: the four-column grid needs 344px and the row has 340px
                  there, and the instrument clips what does not fit - a price cut
                  in half. From `sm` up the wrapper dissolves and the numbers
                  take their two columns. A rent has neither: a price per m² and
                  a mortgage are sale figures. */}
              <span className="col-span-2 flex items-baseline justify-end gap-4 sm:contents">
                <span className="text-right font-mono text-annot text-muted-foreground">
                  {!rent && property.price && property.area_sqm
                    ? t('hero.instrumentPerSqm', {
                        amount: Math.round(property.price / property.area_sqm).toLocaleString(
                          resolveLocale(locale)
                        ),
                        currency,
                      })
                    : ''}
                </span>
                <span
                  className="text-right font-mono text-annot text-success"
                  title={
                    estimate !== null
                      ? tProperty('estimateTitle', {
                          down: ESTIMATE.downPaymentPercent,
                          years: ESTIMATE.loanYears,
                          rate: ESTIMATE.interestRate,
                        })
                      : undefined
                  }
                >
                  {estimate !== null
                    ? t('hero.instrumentPerMonth', {
                        amount: money(Math.round(estimate), currency),
                      })
                    : ''}
                </span>
              </span>
            </div>
          );
        })}
      </div>

      <div className="mt-auto flex items-center justify-between gap-3 px-3.5 py-2 text-annot text-muted-foreground">
        <span className="flex flex-col gap-0.5">
          <span>{t('hero.instrumentNote')}</span>
          {state.results.some((property) => !isRentalListing(property)) ? (
            <span>
              {t('hero.instrumentAssumption', {
                down: ESTIMATE.downPaymentPercent,
                years: ESTIMATE.loanYears,
                rate: ESTIMATE.interestRate,
              })}
            </span>
          ) : null}
        </span>
        <a
          href={withSlot(`/${locale}/search`, LANDING_SLOTS.instrument)}
          className="inline-flex min-h-11 shrink-0 items-center text-foreground hover:underline focus-visible:outline-2 focus-visible:outline-ring"
        >
          {t('hero.instrumentOpenAll', { count: state.count })}
        </a>
      </div>
    </div>
  );
}
