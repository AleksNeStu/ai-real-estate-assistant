import Link from 'next/link';
import { getTranslations } from 'next-intl/server';

import { PAGE_SECTION } from '@/components/ui/page-shell';
import { fetchServerPlaceCatalogue } from '@/lib/api/server';
import type { PlaceSummary } from '@/lib/api/places';
import { atTheHead, placeName } from './place-name';

/** The fewest resales a page is made of, as `services/register_places.py` counts them. */
export const ENOUGH_FOR_A_PAGE = 100;

/** How long the valuation waits for the list before it goes out without it. */
const BUDGET_MS = 2500;

/** Links to places, side by side. */
export function PlaceLinks({ links }: { links: { name: string; href: string }[] }) {
  return (
    <ul className="m-0 flex list-none flex-wrap gap-x-4 gap-y-1 p-0">
      {links.map(({ name, href }) => (
        <li key={href}>
          <Link
            href={href}
            className="inline-flex min-h-6 items-center text-app font-medium text-foreground underline-offset-4 hover:underline"
          >
            {name}
          </Link>
        </li>
      ))}
    </ul>
  );
}

/**
 * Every place with a page, by voivodeship.
 *
 * The way from the valuation to any of them, for a reader and for a crawler: the links are
 * in the first response, also while a voivodeship is closed. That is why it is awaited and
 * not streamed: what is streamed stays hidden from whoever runs no script.
 */
export async function PlaceDirectory({ locale }: { locale: string }) {
  const places = (await fetchServerPlaceCatalogue(BUDGET_MS))?.places ?? [];
  const regions = new Map<string, PlaceSummary[]>();
  for (const place of places) {
    regions.set(place.region, [...(regions.get(place.region) ?? []), place]);
  }
  if (!regions.size) return null;

  const t = await getTranslations({ locale, namespace: 'pages.place' });
  const byName = new Intl.Collator('pl').compare;
  const links = (own: PlaceSummary[], kind: PlaceSummary['kind']) =>
    own
      .filter((place) => place.kind === kind)
      .map((place) => ({
        name: atTheHead(placeName(t, locale, { kind, place: place.name, district: '' })),
        href: `/${locale}/valuation/${place.slug}`,
      }))
      .sort((a, b) => byName(a.name, b.name));

  return (
    <section
      aria-labelledby="place-directory"
      data-testid="place-directory"
      className={PAGE_SECTION}
    >
      <h2 id="place-directory" className="text-title font-semibold">
        {t('directory.title')}
      </h2>
      <p className="mt-2 max-w-measure text-body text-muted-foreground">
        {t('directory.lede', { enough: ENOUGH_FOR_A_PAGE })}
      </p>
      <div className="mt-6 border-t border-foreground">
        {[...regions]
          .sort(([a], [b]) => byName(a, b))
          .map(([region, own]) => (
            <details key={region} className="border-b border-border">
              <summary className="flex min-h-12 cursor-pointer items-center justify-between gap-4 text-body font-medium">
                <span>{region}</span>
                <span className="font-mono text-annot font-normal text-muted-foreground">
                  {own.length}
                </span>
              </summary>
              <div className="flex flex-col gap-4 pb-5">
                {(['city', 'county'] as const).map((kind) => {
                  const found = links(own, kind);
                  return found.length ? (
                    <div key={kind} className="flex flex-col gap-1.5">
                      <h3 className="m-0 text-annot font-normal text-muted-foreground">
                        {t(kind === 'city' ? 'directory.towns' : 'directory.counties')}
                      </h3>
                      <PlaceLinks links={found} />
                    </div>
                  ) : null;
                })}
              </div>
            </details>
          ))}
      </div>
    </section>
  );
}
