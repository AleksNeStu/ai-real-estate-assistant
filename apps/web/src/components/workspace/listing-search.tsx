'use client';

import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

/** The words a list of properties is searched with. */
export function ListingSearch({ id, onSearch }: { id: string; onSearch: (words: string) => void }) {
  const t = useTranslations('workspace.listings');
  const tCommon = useTranslations('common');

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSearch(String(new FormData(event.currentTarget).get('q') ?? '').trim());
  };

  return (
    <form onSubmit={submit} className="flex gap-2" role="search">
      <Label htmlFor={id} className="sr-only">
        {t('search')}
      </Label>
      <Input id={id} name="q" type="search" maxLength={100} placeholder={t('search')} />
      <Button type="submit" variant="outline">
        {tCommon('search')}
      </Button>
    </form>
  );
}
