'use client';

import { useCallback, useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';
import { useTranslations } from 'next-intl';
import { Pause, Play } from 'lucide-react';

import { PropertyCard } from '@/components/property';
import { ResultsLedger } from '@/components/search/results-ledger';
import { PlaceFiguresView } from '@/components/valuation/place-figures';
import { StillMap } from '@/components/map/still-map';
import { formatPrice } from '@/lib/format';
import { pinLabel } from '@/lib/map-marker-html';

import { DEMO_COUNT, DEMO_PARSED, DEMO_REGISTER, DEMO_RESULTS, SNAPSHOT_TAKEN } from './fixture';

/**
 * The walkthrough of the first screen: the visitor's path to the official
 * price, in five numbered steps of the real interface.
 *
 * Each panel is the product's own component over a snapshot of what the demo
 * answered (see `fixture.ts`), framed as the browser shows it. The panels are
 * a picture of the product, so their contents are inert; the tabs are the
 * control.
 *
 * - WAI-ARIA tabs: arrow keys, Home and End move between the steps.
 * - It advances on its own, and stops for a visitor who reads: on hover, on
 *   focus inside, and on the visible pause button.
 * - Under `prefers-reduced-motion` it never advances on its own.
 * - The stage has a fixed aspect ratio, so a step never moves the page.
 */

export const STEP_COUNT = 5;

/** How long a step stays before the next one. A reading pace, unverified, from practice. */
export const STEP_MS = 6500;

export interface WalkthroughStep {
  /** The address the step is at, as the browser would show it. */
  path: (locale: string, question: string) => string;
}

export const STEPS: WalkthroughStep[] = [
  { path: (locale, question) => `/${locale}/search?q=${encodeURIComponent(question)}` },
  { path: (locale, question) => `/${locale}/search?q=${encodeURIComponent(question)}` },
  { path: (locale) => `/${locale}/property/${DEMO_RESULTS[0].property.id}` },
  { path: (locale) => `/${locale}/valuation/${DEMO_REGISTER.slug}` },
  { path: (locale) => `/${locale}/saved-searches` },
];

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const query = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReduced(query.matches);
    const onChange = (event: MediaQueryListEvent) => setReduced(event.matches);
    query.addEventListener?.('change', onChange);
    return () => query.removeEventListener?.('change', onChange);
  }, []);
  return reduced;
}

export function Walkthrough({ locale }: { locale: string }) {
  const t = useTranslations('landing.walkthrough');
  const baseId = useId();
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);
  const [hovering, setHovering] = useState(false);
  const [focused, setFocused] = useState(false);
  const reducedMotion = usePrefersReducedMotion();
  const tabs = useRef<Array<HTMLButtonElement | null>>([]);

  const running = !paused && !hovering && !focused && !reducedMotion;

  const select = useCallback((index: number, moveFocus = false) => {
    const next = (index + STEP_COUNT) % STEP_COUNT;
    setActive(next);
    if (moveFocus) tabs.current[next]?.focus();
  }, []);

  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    const keys: Record<string, number> = {
      ArrowRight: active + 1,
      ArrowLeft: active - 1,
      Home: 0,
      End: STEP_COUNT - 1,
    };
    if (!(event.key in keys)) return;
    event.preventDefault();
    select(keys[event.key], true);
  };

  const tabId = (index: number) => `${baseId}-tab-${index}`;
  const panelId = (index: number) => `${baseId}-panel-${index}`;

  return (
    <section
      aria-labelledby={`${baseId}-title`}
      className="flex flex-col gap-4"
      onMouseEnter={() => setHovering(true)}
      onMouseLeave={() => setHovering(false)}
      onFocus={() => setFocused(true)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setFocused(false);
      }}
      data-testid="walkthrough"
    >
      <h2 id={`${baseId}-title`} className="sr-only">
        {t('title')}
      </h2>

      <div className="flex items-end gap-3">
        <div
          role="tablist"
          aria-label={t('title')}
          className="grid min-w-0 flex-1 grid-cols-5 gap-2"
        >
          {STEPS.map((_, index) => {
            const selected = index === active;
            return (
              <button
                key={index}
                ref={(element) => {
                  tabs.current[index] = element;
                }}
                type="button"
                role="tab"
                id={tabId(index)}
                aria-selected={selected}
                aria-controls={panelId(index)}
                tabIndex={selected ? 0 : -1}
                onClick={() => select(index)}
                onKeyDown={onKeyDown}
                className="group flex min-h-11 min-w-0 flex-col gap-2 rounded-sm pt-1 text-left focus-visible:outline-2 focus-visible:outline-ring"
              >
                <span className="flex min-w-0 items-baseline gap-1.5 text-label">
                  <span className="font-mono text-annot text-muted-foreground">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <span
                    className={`hidden truncate sm:inline ${selected ? 'font-semibold text-foreground' : 'text-muted-foreground group-hover:text-foreground'}`}
                  >
                    {t(`steps.${index + 1}.tab`)}
                  </span>
                </span>
                <span className="relative block h-0.5 overflow-hidden rounded-full bg-border">
                  {selected ? (
                    <span
                      key={active}
                      className="walkthrough-progress absolute inset-y-0 left-0 bg-action"
                      data-running={running ? 'true' : 'false'}
                      data-testid="walkthrough-progress"
                      style={{ animationDuration: `${STEP_MS}ms` }}
                      // The bar IS the clock: the step moves on when it is
                      // full, and a paused bar holds the step where it is.
                      onAnimationEnd={() => {
                        if (running) select(active + 1);
                      }}
                    />
                  ) : null}
                </span>
              </button>
            );
          })}
        </div>

        <button
          type="button"
          onClick={() => setPaused((value) => !value)}
          aria-pressed={paused}
          aria-label={paused ? t('play') : t('pause')}
          title={paused ? t('play') : t('pause')}
          className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-md border border-border text-foreground hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring"
        >
          {paused ? (
            <Play className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Pause className="h-4 w-4" aria-hidden="true" />
          )}
        </button>
      </div>

      <div className="overflow-hidden rounded-xl border border-border bg-card shadow-stage">
        {/* The browser frame: three dots and the address the step is at. */}
        <div className="flex items-center gap-3 border-b border-border bg-band px-3.5 py-2">
          <span className="flex gap-1.5" aria-hidden="true">
            <span className="h-2.5 w-2.5 rounded-full bg-border" />
            <span className="h-2.5 w-2.5 rounded-full bg-border" />
            <span className="h-2.5 w-2.5 rounded-full bg-border" />
          </span>
          <span className="min-w-0 truncate font-mono text-annot text-muted-foreground">
            {STEPS[active].path(locale, t('question'))}
          </span>
        </div>

        <div className="walkthrough-stage relative">
          {STEPS.map((_, index) => (
            <div
              key={index}
              role="tabpanel"
              id={panelId(index)}
              aria-labelledby={tabId(index)}
              hidden={index !== active}
              tabIndex={0}
              className="absolute inset-0 overflow-hidden focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
            >
              <div inert className="h-full">
                <StepPanel index={index} locale={locale} />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* One caption per step, as text: it is what a screen reader and a
          search engine read, and it never sits inside the picture. */}
      <p className="m-0 flex flex-col gap-1 sm:flex-row sm:items-baseline sm:gap-3">
        <span className="font-mono text-annot text-muted-foreground">
          {String(active + 1).padStart(2, '0')} / {String(STEP_COUNT).padStart(2, '0')}
        </span>
        <span className="text-body text-foreground" data-testid="walkthrough-caption">
          {t(`steps.${active + 1}.caption`)}
        </span>
      </p>
      <p className="m-0 text-annot text-muted-foreground">{t('note', { date: SNAPSHOT_TAKEN })}</p>
    </section>
  );
}

/** The real interface of one step, over the snapshot. */
function StepPanel({ index, locale }: { index: number; locale: string }) {
  const t = useTranslations('landing.walkthrough');
  const tSearch = useTranslations('search');
  const tGate = useTranslations('gate');

  if (index === 0) {
    const chips = [
      tSearch('parsed.city', { value: DEMO_PARSED.city ?? '' }),
      tSearch('parsed.maxPrice', {
        value: formatPrice(DEMO_PARSED.max_price ?? 0, 'PLN', locale),
      }),
      tSearch('parsed.type', {
        value: tSearch(`propertyTypes.${DEMO_PARSED.property_type}`).toLowerCase(),
      }),
    ];
    return (
      <div className="relative flex h-full flex-col justify-center gap-6 p-5 sm:p-12">
        {/* The city the sentence is about, out of focus: the answer is one
            step away. */}
        <div aria-hidden="true" className="edge-fade absolute inset-0 opacity-40">
          <StillMap name="krakow" label="" marks={[]} credit={false} className="size-full" />
        </div>
        <div className="relative mx-auto flex w-full max-w-3xl flex-col gap-5">
          <div className="flex items-center gap-3 rounded-xl border border-border bg-popover px-4 py-3 shadow-stage sm:px-5 sm:py-4">
            <span
              className="min-w-0 flex-1 text-body text-foreground sm:text-h3"
              data-testid="wt-question"
            >
              {t('question')}
            </span>
            <span className="rounded-md border border-border bg-muted px-3 py-1.5 text-label font-medium text-foreground">
              {t('ask')}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-label">
            <span className="text-muted-foreground">{t('parsed')}</span>
            {chips.map((chip) => (
              <span
                key={chip}
                className="rounded-md border border-border bg-popover px-2.5 py-1 font-mono text-foreground"
                data-testid="wt-chip"
              >
                {chip}
              </span>
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (index === 1) {
    return (
      <div className="flex h-full flex-col">
        <div className="border-b border-border px-4 py-2.5 font-mono text-annot text-muted-foreground">
          {t('matchesOnMap', { count: DEMO_COUNT, mapped: DEMO_RESULTS.length })}
        </div>
        <div className="grid min-h-0 flex-1 grid-cols-1 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
          <ResultsLedger results={DEMO_RESULTS} query={t('question')} className="overflow-hidden" />
          <StillMap
            name="krakow"
            label={t('mapLabel')}
            className="hidden border-l border-border sm:block"
            marks={DEMO_RESULTS.map(({ property }, position) => ({
              key: property.id ?? String(position),
              lon: property.longitude as number,
              lat: property.latitude as number,
              content: (
                <span
                  className="map-chip"
                  data-active={position === 0 ? 'true' : undefined}
                  data-testid="wt-pin"
                >
                  {pinLabel(property.price, property.currency, locale)}
                </span>
              ),
            }))}
          />
        </div>
      </div>
    );
  }

  if (index === 2) {
    return (
      <div className="flex h-full items-start justify-center p-4 sm:p-8">
        <PropertyCard
          property={DEMO_RESULTS[0].property}
          showFavoriteButton={false}
          showMortgageEstimate
          trackView={false}
          className="w-full max-w-sm"
        />
      </div>
    );
  }

  if (index === 3) {
    return (
      <div className="flex h-full flex-col gap-3 p-4 sm:p-8">
        <span className="text-h3 font-semibold">
          {t('registerTitle', { place: DEMO_REGISTER.place })}
        </span>
        <PlaceFiguresView figures={DEMO_REGISTER} locale={locale} />
      </div>
    );
  }

  const items = [
    ...(tGate.raw('routes.favorites.items') as string[]).slice(0, 2),
    ...(tGate.raw('routes.saved-searches.items') as string[]).slice(0, 2),
  ];
  return (
    <div className="flex h-full flex-col justify-center gap-4 p-5 sm:p-10">
      <span className="text-h3 font-semibold">{t('saveTitle')}</span>
      <ul className="m-0 flex list-none flex-col border-t border-border p-0">
        {items.map((item) => (
          <li
            key={item}
            className="border-b border-border py-2.5 text-app"
            data-testid="wt-save-item"
          >
            {item}
          </li>
        ))}
      </ul>
    </div>
  );
}
