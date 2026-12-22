import type { Metadata } from 'next';
import { getTranslations } from 'next-intl/server';

import { reportSubject } from '@/components/cma/report';
import { ReportView } from '@/components/cma/report-view';
import { pageShellClass } from '@/components/ui/page-shell';
import { EmptyState } from '@/components/ui/states';
import { readSharedReport } from '@/lib/api/server';

interface SharedReportPageProps {
  params: Promise<{ locale: string; token: string }>;
}

/** The link was given to one person, so no search engine lists the page. */
export async function generateMetadata({ params }: SharedReportPageProps): Promise<Metadata> {
  const { locale, token } = await params;
  const t = await getTranslations({ locale, namespace: 'cma' });
  const report = await readSharedReport(token);
  const subject = typeof report === 'string' ? null : reportSubject(report);
  return {
    title: subject ? t('preview.reportTitle', { subject }) : t('shared.title'),
    description: null,
    alternates: { canonical: null, languages: {} },
    openGraph: null,
    robots: { index: false, follow: false },
    referrer: 'no-referrer',
  };
}

/** The report behind a link. It opens without an account. */
export default async function SharedReportPage({ params }: SharedReportPageProps) {
  const { locale, token } = await params;
  const t = await getTranslations({ locale, namespace: 'cma.shared' });
  const report = await readSharedReport(token);

  return (
    <div className={pageShellClass('page', true)}>
      {typeof report === 'string' ? (
        <EmptyState
          title={t(report === 'missing' ? 'missing' : 'unreachable')}
          description={t(report === 'missing' ? 'missingHint' : 'unreachableHint')}
        />
      ) : (
        <ReportView report={report} page />
      )}
    </div>
  );
}
