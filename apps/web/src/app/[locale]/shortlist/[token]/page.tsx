import type { Metadata } from 'next';
import { getTranslations } from 'next-intl/server';

import { PageHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { EmptyState } from '@/components/ui/states';
import { SharedShortlistView } from '@/components/workspace/shared-shortlist';
import { readSharedShortlist } from '@/lib/api/server';

interface SharedShortlistPageProps {
  params: Promise<{ locale: string; token: string }>;
}

/** The link was given to one person, so no search engine lists the page. */
export async function generateMetadata({ params }: SharedShortlistPageProps): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'shortlist' });
  return {
    title: t('title'),
    description: null,
    alternates: { canonical: null, languages: {} },
    openGraph: null,
    robots: { index: false, follow: false },
    referrer: 'no-referrer',
  };
}

/** What an agent picked for a client. It opens without an account. */
export default async function SharedShortlistPage({ params }: SharedShortlistPageProps) {
  const { locale, token } = await params;
  const t = await getTranslations({ locale, namespace: 'shortlist' });
  const shortlist = await readSharedShortlist(token);

  return (
    <div className={pageShellClass('app', true)}>
      {typeof shortlist === 'string' ? (
        <EmptyState
          title={t(shortlist === 'missing' ? 'missing' : 'unreachable')}
          description={t(shortlist === 'missing' ? 'missingHint' : 'unreachableHint')}
        />
      ) : (
        <>
          <PageHeader title={t('title')} description={t('description')} />
          <SharedShortlistView token={token} items={shortlist.items} />
        </>
      )}
    </div>
  );
}
