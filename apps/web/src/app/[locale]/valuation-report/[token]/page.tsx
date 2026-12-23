import type { Metadata } from 'next';
import { getTranslations } from 'next-intl/server';

import { PageHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { EmptyState } from '@/components/ui/states';
import { SharedPaper } from '@/components/workspace/shared-paper';
import { ValuationReport } from '@/components/workspace/valuation-report';
import { readSharedValuation } from '@/lib/api/server';
import { dayInWords } from '@/lib/day';
import { flatAddress } from '@/lib/flat-address';
import { resolveLocale } from '@/lib/format';

interface SharedValuationPageProps {
  params: Promise<{ locale: string; token: string }>;
}

/** The link was given to one person, so no search engine lists the page. */
export async function generateMetadata({ params }: SharedValuationPageProps): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'valuationReport' });
  return {
    title: t('title'),
    description: null,
    alternates: { canonical: null, languages: {} },
    openGraph: null,
    robots: { index: false, follow: false },
    referrer: 'no-referrer',
  };
}

/** What an agent sends to a seller. It opens without an account. */
export default async function SharedValuationPage({ params }: SharedValuationPageProps) {
  const { locale, token } = await params;
  const t = await getTranslations({ locale, namespace: 'valuationReport' });
  const report = await readSharedValuation(token);

  if (typeof report === 'string') {
    return (
      <div className={pageShellClass('app', true)}>
        <EmptyState title={t(report)} description={t(`${report}Hint`)} />
      </div>
    );
  }
  const { company, person, phone, email } = report.brand;
  const area = new Intl.NumberFormat(resolveLocale(locale)).format(report.area_sqm);
  return (
    <div className={pageShellClass('app', true)}>
      {company || person || phone || email ? (
        <div className="mb-6 flex flex-col gap-0.5 border-b border-border pb-4" data-testid="brand">
          <span className="text-body font-semibold text-foreground">{company || person}</span>
          <span className="flex flex-wrap gap-x-4 text-app text-muted-foreground">
            {company && person ? <span className="py-1">{person}</span> : null}
            {phone ? (
              <a className="py-1 hover:underline" href={`tel:${phone.replace(/[^+\d]/g, '')}`}>
                {phone}
              </a>
            ) : null}
            {email ? (
              <a className="break-all py-1 hover:underline" href={`mailto:${email}`}>
                {email}
              </a>
            ) : null}
          </span>
        </div>
      ) : null}
      <PageHeader
        title={<span className="break-words">{flatAddress(report)}</span>}
        description={t('flat', { area, day: dayInWords(report.valued_on, locale, 'long') })}
      />
      <SharedPaper token={token} />
      <ValuationReport figures={report} />
    </div>
  );
}
