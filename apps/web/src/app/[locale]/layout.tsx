import type { Metadata, Viewport } from 'next';
import { Geist, Geist_Mono } from 'next/font/google';
import { NextIntlClientProvider } from 'next-intl';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { TopBar } from '@/components/shell/top-bar';
import { DemoStrip } from '@/components/shell/demo-strip';
import { AppFooter } from '@/components/shell/app-footer';
import { ArrivalReporter } from '@/components/shell/arrival-reporter';
import { SkipNav } from '@/components/layout/SkipNav';
import { Providers } from '@/components/providers';
import { Toaster } from '@/components/ui/sonner';
import { OnboardingTour } from '@/components/onboarding/Tour';
import { UpdateBanner } from '@/components/pwa/update-banner';
import { ErrorBoundary } from '@/components/ErrorBoundary';
import type { Locale } from '@/i18n/config';
import { catalogueFor } from '@/i18n/catalogue';
import { routing } from '@/i18n/routing';
import { CookieConsent } from '@/components/shell/cookie-consent';
import { SITE_URL } from '@/lib/site';
import { ACTION_HEX } from '@/lib/palette';
import { buildStructuredData } from '@/lib/structured-data';
import { OG_IMAGE } from '@/lib/metadata';

/**
 * Open Graph expects a `language_TERRITORY` tag. Every supported locale gets
 * its own — the old ternary declared only Polish and Russian and told the
 * crawlers that the German, Spanish, Italian, Portuguese, Turkish and
 * Ukrainian pages were American English.
 */
const OPEN_GRAPH_LOCALE: Record<Locale, string> = {
  en: 'en_US',
  pl: 'pl_PL',
  ru: 'ru_RU',
  de: 'de_DE',
  es: 'es_ES',
  it: 'it_IT',
  pt: 'pt_PT',
  tr: 'tr_TR',
  uk: 'uk_UA',
};

const geistSans = Geist({
  variable: '--font-geist-sans',
  subsets: ['latin', 'latin-ext'],
});
const geistMono = Geist_Mono({
  variable: '--font-geist-mono',
  subsets: ['latin', 'latin-ext'],
});

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
  // The browser chrome cannot read a CSS token, so the teal is written out
  // in `lib/palette.ts` and asserted against `--action` by the palette test.
  themeColor: ACTION_HEX,
};

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;

  const titles: Record<Locale, string> = {
    pl: 'PropVector AI — Interaktywne Demo',
    en: 'PropVector AI — Interactive Demo',
    ru: 'PropVector AI — Интерактивное демо',
    de: 'PropVector AI — Interaktive Demo',
    es: 'PropVector AI — Demo interactivo',
    it: 'PropVector AI — Demo interattiva',
    pt: 'PropVector AI — Demonstração interativa',
    tr: 'PropVector AI — Etkileşimli Demo',
    uk: 'PropVector AI — Інтерактивне демо',
  };

  const descriptions: Record<Locale, string> = {
    pl: 'PropVector AI Demo — konwersacyjne wyszukiwanie nieruchomości, wycena i analityka rynkowa. Publiczne demo pełnej wersji PropVector AI.',
    en: 'PropVector AI Demo — conversational property search, valuation and market analytics. The public sandbox of the full PropVector AI product.',
    ru: 'PropVector AI Demo — диалоговый поиск недвижимости, оценка и аналитика рынка. Публичная демо-версия продукта PropVector AI.',
    de: 'PropVector AI Demo — dialogische Immobiliensuche, Bewertung und Marktanalyse. Die öffentliche Demo des vollständigen PropVector AI.',
    es: 'PropVector AI Demo — búsqueda conversacional de propiedades, valoración y análisis de mercado. La demo pública del producto PropVector AI.',
    it: 'PropVector AI Demo — ricerca immobiliare conversazionale, valutazione e analisi di mercato. La demo pubblica del prodotto PropVector AI.',
    pt: 'PropVector AI Demo — pesquisa imobiliária conversacional, avaliação e análise de mercado. A demo pública do produto PropVector AI.',
    tr: 'PropVector AI Demo — konuşmaya dayalı emlak arama, değerleme ve pazar analizi. Tam PropVector AI ürününün herkese açık demosu.',
    uk: 'PropVector AI Demo — діалоговий пошук нерухомості, оцінка та аналітика ринку. Публічна демо-версія продукту PropVector AI.',
  };

  return {
    metadataBase: SITE_URL,
    title: {
      default: titles[locale as Locale] || titles.en,
      template: `%s | ${titles[locale as Locale] || titles.en}`,
    },
    description: descriptions[locale as Locale] || descriptions.en,
    keywords: [
      'PropVector AI',
      'PropVector AI Demo',
      'AI real estate',
      'property search',
      'conversational AI',
      'FastAPI',
      'Next.js',
      'ChromaDB',
      'RAG',
      'mortgage calculator',
      'property valuation',
      'open source',
      'self-hosted',
      'real estate analytics',
    ],
    authors: [{ name: 'AleksNeStu', url: 'https://github.com/AleksNeStu' }],
    creator: 'AleksNeStu',
    publisher: 'AleksNeStu',
    category: 'technology',
    alternates: {
      // NO canonical and NO hreflang here on purpose. A layout is inherited
      // by every route below it and does not know which route it is
      // rendering, so what it declares is the same for all of them. The
      // layout used to declare the home page's URL, which told search engines
      // that all thirty routes were duplicates of the home page; the hreflang
      // map it declared had the same shape - every route claimed the nine
      // HOME pages as its translations.
      //
      // Each public route now declares its own cluster: the home page, the
      // public route layouts and the listing page. A route that declares
      // nothing is self-canonical and carries no cluster, which is correct
      // for a page nobody should index.
    },
    openGraph: {
      title: titles[locale as Locale] || titles.en,
      description: descriptions[locale as Locale] || descriptions.en,
      siteName: 'PropVector AI Demo',
      locale: OPEN_GRAPH_LOCALE[locale as Locale] || 'en_US',
      type: 'website',
      images: [OG_IMAGE],
    },
    twitter: {
      card: 'summary_large_image',
      title: titles[locale as Locale] || titles.en,
      description: descriptions[locale as Locale] || descriptions.en,
      images: [OG_IMAGE.url],
      creator: '@AleksNeStu',
    },
    robots: {
      index: true,
      follow: true,
      googleBot: {
        index: true,
        follow: true,
        'max-image-preview': 'large',
        'max-snippet': -1,
      },
    },
    manifest: '/manifest.json',
    icons: {
      icon: [
        { url: '/icon-192x192.svg', sizes: '192x192', type: 'image/svg+xml' },
        { url: '/icon-512x512.svg', sizes: '512x512', type: 'image/svg+xml' },
      ],
      apple: '/apple-touch-icon.png',
    },
    appleWebApp: {
      capable: true,
      statusBarStyle: 'default',
      title: 'PropVector AI',
    },
    formatDetection: {
      telephone: false,
      date: true,
      address: true,
    },
  };
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;

  // Enable static rendering
  setRequestLocale(locale);

  // Default to dark theme for the demo, but allow explicit light choice
  // via localStorage.theme = 'light'. Without the explicit 'light' branch,
  // React's className="dark" hydration overrides any earlier removal, and
  // the page is stuck in dark mode (e.g. screenshot tools can't capture
  // a light theme for a page that pre-renders <html class="dark">).
  const darkThemeScript = `
    (function() {
      // Scripts run: the landing's scroll reveal may hide its blocks until
      // they scroll into view (DESIGN.md §6). Without this class nothing is
      // ever hidden.
      document.documentElement.classList.add('js-reveal');
      try {
        const stored = localStorage.getItem('theme');
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        if (stored === 'light') {
          document.documentElement.classList.remove('dark');
        } else if (stored === 'dark' || (!stored && prefersDark)) {
          document.documentElement.classList.add('dark');
        }
      } catch (e) {
        // Fallback: always use dark mode for demo
        document.documentElement.classList.add('dark');
      }
    })();
  `;

  // Providing all messages to the client. The catalogue is the merged one —
  // the same object the server components read — so a locale that stopped
  // moving renders the English wording of a key it does not carry, in the
  // browser as well.
  const messages = await catalogueFor(locale);

  // The JSON-LD document speaks the language of the reader too — the FAQ
  // answers and the description come from the message catalogue.
  const tSeo = await getTranslations('seo.structuredData');
  const structuredData = buildStructuredData(locale as Locale, {
    description: tSeo('description'),
    keywords: tSeo('keywords'),
    languages: [
      tSeo('languages.en'),
      tSeo('languages.pl'),
      tSeo('languages.ru'),
      tSeo('languages.de'),
      tSeo('languages.es'),
      tSeo('languages.it'),
      tSeo('languages.pt'),
      tSeo('languages.tr'),
      tSeo('languages.uk'),
    ],
    faq: Array.from({ length: 9 }, (_, index) => ({
      question: tSeo(`faq.q${index + 1}`),
      answer: tSeo(`faq.a${index + 1}`),
    })),
  });

  return (
    <html lang={locale} suppressHydrationWarning>
      <head>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify(structuredData),
          }}
        />
        <script
          dangerouslySetInnerHTML={{
            __html: darkThemeScript,
          }}
        />
      </head>
      <body
        className={`${geistSans.variable} ${geistMono.variable} font-sans antialiased min-h-screen flex flex-col`}
      >
        <NextIntlClientProvider messages={messages}>
          <Providers>
            <UpdateBanner />
            <SkipNav />
            <ArrivalReporter />
            <TopBar />
            <DemoStrip />
            <main id="main-content" className="flex-1">
              <ErrorBoundary>{children}</ErrorBoundary>
            </main>
            <AppFooter />
            <OnboardingTour />
            <CookieConsent />
            <Toaster />
          </Providers>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
