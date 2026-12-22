'use client';

import { useState, useEffect } from 'react';
import { RefreshCw, X } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { Button } from '@/components/ui/button';
import { applyUpdate } from '@/lib/sw';
import { cn } from '@/lib/utils';

interface UpdateBannerProps {
  className?: string;
}

/**
 * Update Banner Component
 * Shows when a new version of the service worker is available
 *
 * The version waits: the banner announces it, the visitor accepts it, and
 * only then does the new worker take over. A version that replaced the page
 * on its own would take the reader's work with it.
 *
 * It stands above the page, in the flow of it. Laid over the page it covered
 * the bar - the logo, the menu and the language - and on a phone that was the
 * whole of the navigation.
 */
export function UpdateBanner({ className }: UpdateBannerProps) {
  const [showBanner, setShowBanner] = useState(false);
  const t = useTranslations('designStates');
  const tCommon = useTranslations('common');

  useEffect(() => {
    const handleUpdateAvailable = () => {
      setShowBanner(true);
    };

    window.addEventListener('sw-update-available', handleUpdateAvailable);

    return () => {
      window.removeEventListener('sw-update-available', handleUpdateAvailable);
    };
  }, []);

  const handleUpdate = () => {
    void applyUpdate();
  };

  const handleDismiss = () => {
    setShowBanner(false);
  };

  if (!showBanner) {
    return null;
  }

  return (
    <div
      className={cn(
        'border-b border-border bg-muted px-4 py-2.5 text-center text-label leading-5 text-foreground',
        className
      )}
      role="status"
      aria-live="polite"
    >
      <div className="mx-auto flex max-w-page items-center justify-center gap-3">
        <RefreshCw className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
        <span>{t('update.title')}</span>
        <Button variant="outline" size="sm" onClick={handleUpdate}>
          {t('update.reload')}
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={handleDismiss}
          className="text-muted-foreground hover:text-foreground"
          aria-label={tCommon('dismissUpdate')}
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </Button>
      </div>
    </div>
  );
}
