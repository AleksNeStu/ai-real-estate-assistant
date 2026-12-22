import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';

import { languageAlternates, OG_IMAGE } from '@/lib/metadata';
import { absoluteUrl } from '@/lib/site';

import { BeforeAfter } from '@/components/landing/before-after';
import { CompareTable } from '@/components/landing/compare-table';
import { DataCoverage } from '@/components/landing/data-coverage';
import { HostedTier } from '@/components/landing/hosted-tier';
import { Faq } from '@/components/landing/faq';
import { FinalCta } from '@/components/landing/final-cta';
import { LandingFooter } from '@/components/landing/footer';
import { FeatureLedger } from '@/components/landing/feature-ledger';
import { RevealObserver } from '@/components/landing/reveal-observer';
import { Section } from '@/components/landing/section';
import { Hero } from '@/components/landing/hero';
import { OpenSource } from '@/components/landing/open-source';
import { StudioStrip } from '@/components/landing/studio-strip';

/**
 * The landing of the open-source version.
 *
 * It is the root of the public address, so it has to do two jobs at once:
 * explain what the thing is, and get the visitor into it. The demo needs no
 * account, so the deepest ask on the page is an e-mail address - and the
 * three ways forward are all open.
 */
/**
 * The metadata of the landing page.
 *
 * The landing is the one page every visitor arrives at, and the one page
 * whose address has to be unambiguous: it is the root of the public domain,
 * and it exists in nine languages. It declares its own canonical and its own
 * hreflang cluster, because the layout - which every route inherits - cannot
 * know which route it is rendering.
 */
export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  const url = absoluteUrl(`/${locale}`);

  // The title and the description are NOT declared here: the layout already
  // carries them, one pair per language, and it is the layer that knows the
  // product's name in every language the site ships. Only the canonical and
  // the cluster are the page's own - the layout cannot declare them, because
  // a layout is inherited by every route below it and does not know which
  // route it is rendering.
  return {
    alternates: {
      canonical: url,
      languages: languageAlternates('/'),
    },
    openGraph: {
      url,
      siteName: 'PropVector AI Demo',
      type: 'website',
      // A page that declares its own social block replaces the layout's, so
      // the image has to be named here or the landing page has no picture in
      // a link preview.
      images: [OG_IMAGE],
    },
  };
}

export default async function Home({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations('landing');

  const limits = [1, 2, 3];

  return (
    <div className="flex flex-col">
      <Hero locale={locale} />
      <BeforeAfter />
      <FeatureLedger locale={locale} />
      <DataCoverage />

      <Section>
        <div className="grid grid-cols-1 gap-14 lg:grid-cols-[360px_minmax(0,1fr)]">
          <h2 className="text-section font-semibold">{t('limits.title')}</h2>
          <dl className="m-0 border-t border-foreground">
            {limits.map((index) => (
              <div
                key={index}
                className="grid grid-cols-1 items-baseline gap-6 border-b border-border py-4.5 sm:grid-cols-[230px_minmax(0,1fr)]"
              >
                <dt className="font-semibold">{t(`limits.${index}.title`)}</dt>
                <dd className="m-0 text-muted-foreground">{t(`limits.${index}.text`)}</dd>
              </div>
            ))}
          </dl>
        </div>
      </Section>

      <HostedTier />
      <CompareTable />
      <Faq locale={locale} />
      <FinalCta locale={locale} />
      <OpenSource />
      <StudioStrip />
      <LandingFooter locale={locale} />
      <RevealObserver />
    </div>
  );
}
