import type { Metadata, Viewport } from 'next';
import { cookies } from 'next/headers';
import { notFound } from 'next/navigation';
import { WebMcpProvider } from '@/components/webmcp/webmcp-provider';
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
import { isValidLocale, type Locale } from '@/i18n/config';
import { catalogueFor } from '@/i18n/catalogue';
import { routing } from '@/i18n/routing';
import { CookieConsent } from '@/components/shell/cookie-consent';
import { extensions } from '@/extensions';
import { DeploymentProvider } from '@/lib/deployment';
import { SITE_NAME } from '@/lib/distribution';
import { SITE_URL } from '@/lib/site';
import { parseTheme, THEME_COLOR, THEME_COOKIE, THEME_SCRIPT } from '@/lib/theme';
import { buildStructuredData, inlineJsonLd } from '@/lib/structured-data';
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
  fr: 'fr_FR',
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

export async function generateViewport(): Promise<Viewport> {
  const theme = parseTheme((await cookies()).get(THEME_COOKIE)?.value);
  return {
    width: 'device-width',
    initialScale: 1,
    maximumScale: 5,
    // The browser chrome takes the page's ground, so the bar above the page
    // reads as the page. `chooseTheme` keeps both in step with the choice.
    themeColor: [
      { media: '(prefers-color-scheme: dark)', color: THEME_COLOR[theme] },
      { media: '(prefers-color-scheme: light)', color: THEME_COLOR[theme] },
    ],
  };
}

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
    pl: 'PropVector AI – interaktywne demo',
    en: 'PropVector AI — Interactive Demo',
    ru: 'PropVector AI — Интерактивное демо',
    de: 'PropVector AI — Interaktive Demo',
    fr: 'PropVector AI — Démo interactive',
    es: 'PropVector AI — Demo interactivo',
    it: 'PropVector AI — Demo interattiva',
    pt: 'PropVector AI — Demonstração interativa',
    tr: 'PropVector AI — Etkileşimli Demo',
    uk: 'PropVector AI — Інтерактивне демо',
  };

  const descriptions: Record<Locale, string> = {
    pl: 'Analiza cen dla biura nieruchomości: podobne transakcje z Rejestru Cen Nieruchomości i zmierzona dokładność. Panel agenta, wyszukiwanie i czat, open source.',
    en: "Price analysis for estate agencies in Poland: the registered sales behind every price, and a measured accuracy. An agent's workspace, search and chat, open source.",
    ru: 'Анализ цен для агентств недвижимости в Польше: сделки из реестра за каждой ценой и измеренная точность. Рабочее место риелтора, поиск и чат, открытый код.',
    de: 'PropVector AI Demo — dialogische Immobiliensuche, Bewertung und Marktanalyse. Die öffentliche Demo des vollständigen PropVector AI.',
    fr: 'PropVector AI Demo — recherche immobilière en langage courant, estimation et analyse du marché. La démo publique du produit PropVector AI.',
    es: 'PropVector AI Demo — búsqueda conversacional de propiedades, valoración y análisis de mercado. La demo pública del producto PropVector AI.',
    it: 'PropVector AI Demo — ricerca immobiliare conversazionale, valutazione e analisi di mercato. La demo pubblica del prodotto PropVector AI.',
    pt: 'PropVector AI Demo — pesquisa imobiliária conversacional, avaliação e análise de mercado. A demo pública do produto PropVector AI.',
    tr: 'PropVector AI Demo — konuşmaya dayalı emlak arama, değerleme ve pazar analizi. Tam PropVector AI ürününün herkese açık demosu.',
    uk: 'PropVector AI Demo — діалоговий пошук нерухомості, оцінка та аналітика ринку. Публічна демо-версія продукту PropVector AI.',
  };

  const { site } = extensions;
  const title = site?.title(locale) ?? (titles[locale as Locale] || titles.en);
  const description =
    site?.description(locale) ?? (descriptions[locale as Locale] || descriptions.en);
  const author = site?.publisher ?? { name: 'AleksNeStu', url: 'https://github.com/AleksNeStu' };

  return {
    metadataBase: SITE_URL,
    title: {
      default: title,
      template: `%s | ${site?.name ?? title}`,
    },
    description,
    keywords: site?.keywords ?? [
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
    authors: [author],
    creator: author.name,
    publisher: author.name,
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
      title,
      description,
      siteName: SITE_NAME,
      locale: OPEN_GRAPH_LOCALE[locale as Locale] || 'en_US',
      type: 'website',
      images: [OG_IMAGE],
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
      images: [OG_IMAGE.url],
      ...(site ? {} : { creator: '@AleksNeStu' }),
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

  // A path with a dot in it never passes the proxy, so "/index.php" arrives
  // here as a language. It is a page that does not exist.
  if (!isValidLocale(locale)) notFound();

  // Enable static rendering
  setRequestLocale(locale);

  const theme = parseTheme((await cookies()).get(THEME_COOKIE)?.value);
  const webMcpToken = process.env.WEBMCP_ORIGIN_TRIAL_TOKEN?.trim();

  // Providing all messages to the client. The catalogue is the merged one —
  // the same object the server components read — so a locale that stopped
  // moving renders the English wording of a key it does not carry, in the
  // browser as well.
  const messages = await catalogueFor(locale);

  // The JSON-LD document speaks the language of the reader too.
  const tSeo = await getTranslations('seo.structuredData');
  const structuredData = buildStructuredData(locale as Locale, {
    description: tSeo('description'),
    keywords: tSeo('keywords'),
    languages: [
      tSeo('languages.en'),
      tSeo('languages.pl'),
      tSeo('languages.ru'),
      tSeo('languages.de'),
      tSeo('languages.fr'),
      tSeo('languages.es'),
      tSeo('languages.it'),
      tSeo('languages.pt'),
      tSeo('languages.tr'),
      tSeo('languages.uk'),
    ],
  });

  return (
    <html lang={locale} className={theme === 'dark' ? 'dark' : undefined} suppressHydrationWarning>
      <head>
        {/* The browser trial WebMCP runs under. Without a token the tools are
            there only for a visitor who switched the feature on. */}
        {webMcpToken ? <meta httpEquiv="origin-trial" content={webMcpToken} /> : null}
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: inlineJsonLd(structuredData),
          }}
        />
        <script
          dangerouslySetInnerHTML={{
            __html: THEME_SCRIPT,
          }}
        />
      </head>
      <body
        className={`${geistSans.variable} ${geistMono.variable} font-sans antialiased min-h-screen flex flex-col`}
      >
        <NextIntlClientProvider messages={messages}>
          <DeploymentProvider demo={process.env.NEXT_PUBLIC_DEMO_MODE === 'true'}>
            <Providers>
              <UpdateBanner />
              <SkipNav />
              <ArrivalReporter />
              <WebMcpProvider />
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
          </DeploymentProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
