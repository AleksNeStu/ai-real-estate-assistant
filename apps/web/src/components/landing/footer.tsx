import { getTranslations } from 'next-intl/server';

import { BuildMetadata } from '@/components/layout/build-metadata';
import { OutboundLink } from '@/components/shell/outbound-link';
import { CookieSettingsLink } from '@/components/shell/cookie-consent';
import { LANDING_SLOTS, type UtmCampaign, withSlot, withUtm } from '@/lib/utm';

/**
 * The footer of the landing.
 *
 * Four columns: what this is, where to use it, where the code is, and who
 * stands behind it. The studio column carries the two products that exist -
 * the hosted version and the studio.
 *
 * A link that leaves the site reports its click: the outbound link carries
 * the destination, the slot and the campaign, so the funnel can say which
 * line of the footer carried the visitor away. A link that stays on the site
 * carries no outbound target - it is an arrival, not a departure.
 */
type FooterLink = {
  label: string;
  href: string;
  external?: boolean;
  /** The destination the click is reported under. Absent for a same-site link. */
  outboundTarget?: string;
  campaign?: UtmCampaign;
};

/** The order the footer has always shown them in. */
const LOCALE_ORDER = ['en', 'pl', 'ru', 'de', 'es', 'it', 'pt', 'tr', 'uk'] as const;

/** Each language in its own words, so the link is named for the reader who needs it. */
const LOCALE_NAMES: Record<string, string> = {
  en: 'English',
  pl: 'Polski',
  ru: 'Русский',
  de: 'Deutsch',
  es: 'Español',
  it: 'Italiano',
  pt: 'Português',
  tr: 'Türkçe',
  uk: 'Українська',
};

export async function LandingFooter({ locale }: { locale: string }) {
  const t = await getTranslations('landing');

  const product: FooterLink[] = [
    { label: t('footer.productLiveDemo'), href: withSlot(`/${locale}/search`, 'footer') },
    { label: t('footer.productAssistant'), href: withSlot(`/${locale}/chat`, 'footer') },
    {
      label: t('footer.productCityOverview'),
      href: withSlot(`/${locale}/city-overview`, 'footer'),
    },
    { label: t('footer.productAgents'), href: withSlot(`/${locale}/agents`, 'footer') },
  ];

  const openSource: FooterLink[] = [
    {
      label: t('footer.openSourceGithub'),
      href: withUtm('https://github.com/AleksNeStu/ai-real-estate-assistant', {
        medium: 'landing',
        campaign: 'oss',
        content: LANDING_SLOTS.footer,
      }),
      external: true,
      outboundTarget: 'github.com',
      campaign: 'oss' as const,
    },
    {
      label: t('footer.openSourceDocs'),
      href: withUtm(
        'https://github.com/AleksNeStu/ai-real-estate-assistant/blob/main/docs/development/QUICKSTART_5MIN.md',
        { medium: 'landing', campaign: 'oss', content: 'footer_docs' }
      ),
      external: true,
      outboundTarget: 'github.com',
      campaign: 'oss' as const,
    },
    {
      label: t('footer.openSourceDiscussions'),
      href: withUtm('https://github.com/AleksNeStu/ai-real-estate-assistant/discussions', {
        medium: 'landing',
        campaign: 'oss',
        content: 'footer',
      }),
      external: true,
      outboundTarget: 'github.com',
      campaign: 'oss' as const,
    },
  ];

  const studio: FooterLink[] = [
    {
      label: t('footer.studioPropVector'),
      href: withUtm('https://propvectorai.com/', {
        medium: 'landing',
        campaign: 'propvector',
        content: 'footer',
      }),
      external: true,
      outboundTarget: 'propvectorai.com',
      campaign: 'propvector' as const,
    },
    {
      label: t('footer.studioNestLab'),
      href: withUtm('https://nestlab.tech/', {
        medium: 'landing',
        campaign: 'studio',
        content: 'footer',
      }),
      external: true,
      outboundTarget: 'nestlab.tech',
      campaign: 'studio' as const,
    },
    {
      label: t('footer.studioServices'),
      href: withUtm('https://nestlab.tech/services', {
        medium: 'landing',
        campaign: 'studio',
        content: 'footer',
      }),
      external: true,
      outboundTarget: 'nestlab.tech',
      campaign: 'studio' as const,
    },
  ];

  const legal: FooterLink[] = [
    { label: t('footer.privacy'), href: withSlot(`/${locale}/privacy`, 'footer') },
    { label: t('footer.terms'), href: withSlot(`/${locale}/terms`, 'footer') },
  ];

  const columns = [
    { title: t('footer.product'), links: product },
    { title: t('footer.openSource'), links: openSource },
    { title: t('footer.studio'), links: studio },
    { title: t('footer.legal'), links: legal },
  ];

  return (
    <footer className="border-t border-border">
      <div className="mx-auto grid max-w-page grid-cols-1 gap-10 px-6 pb-8 pt-12 text-app md:grid-cols-[minmax(0,1.5fr)_repeat(4,minmax(0,1fr))]">
        <div className="flex flex-col gap-3">
          <span className="font-semibold">{t('footer.brand')}</span>
          <span className="max-w-xs text-muted-foreground">{t('footer.tagline')}</span>
          <span className="text-annot text-muted-foreground">{t('footer.licenceText')}</span>
        </div>

        {columns.map((column) => (
          <div key={column.title} className="flex flex-col gap-1.5">
            <span className="mb-1 font-semibold">{column.title}</span>
            {column.links.map((link) =>
              link.outboundTarget ? (
                <OutboundLink
                  key={link.label}
                  outboundTarget={link.outboundTarget}
                  campaign={link.campaign}
                  slot={LANDING_SLOTS.footer}
                  href={link.href}
                  className="inline-flex items-center py-2.5 text-muted-foreground transition-colors hover:text-foreground md:py-0"
                >
                  {link.label}
                </OutboundLink>
              ) : (
                <a
                  key={link.label}
                  href={link.href}
                  className="inline-flex items-center py-2.5 text-muted-foreground transition-colors hover:text-foreground md:py-0"
                >
                  {link.label}
                </a>
              )
            )}
            {column.links === legal && (
              <CookieSettingsLink className="inline-flex items-center py-2.5 text-left text-muted-foreground transition-colors hover:text-foreground md:py-0" />
            )}
          </div>
        ))}
      </div>

      <div className="mx-auto flex max-w-page flex-col gap-1 border-t border-border px-6 pb-16 pt-3.5 text-annot text-muted-foreground sm:flex-row sm:justify-between">
        <span>{t('footer.bottom')}</span>
        <nav
          aria-label={t('footer.localesLabel')}
          className="flex flex-wrap items-center font-mono"
        >
          {LOCALE_ORDER.map((code) => (
            <a
              key={code}
              href={`/${code}`}
              lang={code}
              hrefLang={code}
              // The name carries the code the reader sees: a visible label
              // that is not part of the accessible name is a violation of
              // WCAG 2.5.3 (axe: `label-content-name-mismatch`), and the
              // code is what the reader is looking at.
              //
              // The code is written after a comma rather than in brackets:
              // axe strips a parenthetical before it compares the two, so
              // "Polski (PL)" reads to the scanner as the name "Polski",
              // and the visible "PL" is nowhere in it.
              aria-label={`${LOCALE_NAMES[code] ?? code}, ${code.toUpperCase()}`}
              aria-current={code === locale ? 'true' : undefined}
              className={`inline-flex min-h-11 min-w-11 items-center justify-center hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring ${
                code === locale ? 'font-semibold text-foreground' : ''
              }`}
            >
              {code.toUpperCase()}
            </a>
          ))}
        </nav>
      </div>

      <div className="mx-auto max-w-page border-t border-border px-6 pb-16 pt-3.5">
        <BuildMetadata />
      </div>
    </footer>
  );
}
