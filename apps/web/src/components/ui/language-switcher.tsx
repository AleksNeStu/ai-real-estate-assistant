'use client';

import { useEffect, useState } from 'react';
import { Globe, Loader2 } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { localeFlags, localeNames, locales, type Locale } from '@/i18n/config';
import { usePathname } from '@/i18n/navigation';
import { leaveFor } from '@/lib/leave';

const ONE_YEAR_SECONDS = 365 * 24 * 60 * 60;

/**
 * The language of the interface.
 *
 * A choice loads the page anew. The language is the root of the document -
 * `<html lang>`, the fonts, every message - and a transition inside the page
 * had to take the whole tree down and build it again: what the visitor had
 * done was gone, a slow answer showed nothing at all, and a node the new tree
 * did not know stayed on the screen. A load keeps the address with its query,
 * so a search is still the same search, and the browser shows that it works.
 */
export function LanguageSwitcher() {
  const locale = useLocale() as Locale;
  const t = useTranslations('common');
  const pathname = usePathname();
  const [leaving, setLeaving] = useState(false);

  // "Back" can bring this very page out of the browser's cache.
  useEffect(() => {
    const arrived = () => setLeaving(false);
    window.addEventListener('pageshow', arrived);
    return () => window.removeEventListener('pageshow', arrived);
  }, []);

  const switchLocale = (chosen: Locale) => {
    if (chosen === locale) return;
    document.cookie = `NEXT_LOCALE=${chosen};path=/;max-age=${ONE_YEAR_SECONDS};SameSite=Lax`;
    setLeaving(true);
    const { search, hash } = window.location;
    leaveFor(`/${chosen}${pathname === '/' ? '' : pathname}${search}${hash}`);
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          // The name carries the code the button shows: a name that leaves
          // out the visible text is a name a reader cannot match to what is
          // on the screen. The code is not in brackets - a name in brackets
          // reads as an aside, and an aside is not the text on the screen.
          aria-label={`${t('changeLanguage')}: ${locale}`}
          aria-busy={leaving}
          disabled={leaving}
          data-testid="language-switcher"
          className="gap-1 px-2 text-annot font-medium uppercase"
        >
          {leaving ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <Globe className="w-3.5 h-3.5" aria-hidden="true" />
          )}
          {locale}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        {locales.map((loc) => (
          <DropdownMenuItem
            key={loc}
            onSelect={() => switchLocale(loc)}
            className={loc === locale ? 'bg-accent' : ''}
            aria-current={loc === locale ? 'true' : undefined}
          >
            <span className="mr-2">{localeFlags[loc]}</span>
            {localeNames[loc]}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
