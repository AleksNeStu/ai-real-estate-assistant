'use client';

import { useTranslations } from 'next-intl';

import { useIsDemo } from '@/lib/deployment';

/**
 * The "Preview signed-in state" escape hatch of the gate.
 *
 * On a demo deployment the account routes are worth looking at before anyone
 * signs in - the design is a part of the product, and the operator wants to
 * see the pages the way a signed-in visitor gets them. The flag is a plain
 * localStorage key, so it changes what the browser shows and nothing else:
 * no account is created, no server state is touched.
 *
 * The button is only offered when the deployment is a demo.
 */

const PREVIEW_KEY = 're2-auth';

export function GatePreview() {
  const t = useTranslations('gate');
  const isDemo = useIsDemo();

  if (!isDemo) {
    return null;
  }

  return (
    <button
      type="button"
      onClick={() => {
        window.localStorage.setItem(PREVIEW_KEY, '1');
        window.location.reload();
      }}
      className="inline-flex h-10 items-center border-0 bg-transparent px-3 text-label text-muted-foreground underline underline-offset-3 transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
    >
      {t('preview')}
    </button>
  );
}
