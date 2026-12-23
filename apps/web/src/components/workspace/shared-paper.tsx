'use client';

import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { sharedValuationPaper } from '@/lib/api';

/** The report as a file, for the reader of a link. Their browser asks for it. */
export function SharedPaper({ token }: { token: string }) {
  const t = useTranslations('valuationReport');
  const locale = useLocale();
  return (
    <Button variant="outline" className="my-5 self-start" asChild>
      <a href={sharedValuationPaper(token, locale === 'pl' ? 'pl' : 'en')} download>
        {t('download')}
      </a>
    </Button>
  );
}
