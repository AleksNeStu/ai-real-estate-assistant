'use client';

import { useEffect, useRef } from 'react';
import { useTranslations } from 'next-intl';

import { OutboundLink } from '@/components/shell/outbound-link';
import { useCapabilities } from '@/hooks/useCapabilities';
import { useIsDemo } from '@/lib/deployment';
import { cn } from '@/lib/utils';
import { APP_SLOTS, withUtm } from '@/lib/utm';

/**
 * The strip under the top bar of the application.
 *
 * It states what the visitor is looking at: a demo that answers with a model
 * the studio pays for, so exploring costs nothing and no key is needed. The
 * link goes to the quick start, because the other way to run this is with
 * your own key.
 *
 * A copy somebody runs without a provider key has no model at all, and the
 * strip says that instead.
 */
export function DemoStrip() {
  const t = useTranslations('shell');
  const isDemo = useIsDemo();
  const { capabilities } = useCapabilities();
  const noModel = capabilities?.llm?.mode === 'none';
  const stripRef = useRef<HTMLDivElement>(null);

  // A route that fills the window (the chat) subtracts the strip's height,
  // and the strip's height is not a constant: it wraps on a narrow screen.
  // The measured value goes on the body, where every route reads it.
  useEffect(() => {
    const strip = stripRef.current;
    if (!isDemo || !strip) return;

    const write = () => {
      document.body.style.setProperty('--strip-h', `${strip.offsetHeight}px`);
    };
    write();
    const observer = new ResizeObserver(write);
    observer.observe(strip);
    return () => {
      observer.disconnect();
      document.body.style.removeProperty('--strip-h');
    };
  }, [isDemo]);

  if (!isDemo) {
    return null;
  }

  return (
    <div
      ref={stripRef}
      data-demo-strip=""
      role="status"
      className="flex min-h-9 items-center justify-center gap-2.5 border-b border-border bg-band px-4 py-1.5 text-label text-muted-foreground sm:px-6"
    >
      <span
        className={cn(
          'mt-1.5 size-1.5 shrink-0 self-start rounded-full',
          noModel ? 'bg-muted-foreground' : 'bg-success'
        )}
        aria-hidden="true"
      />
      <span className="min-w-0">
        <span className="font-medium text-foreground">
          {t(noModel ? 'demoStrip.noModelPill' : 'demoPill')}.
        </span>{' '}
        {t(noModel ? 'demoStrip.noModelNote' : 'demoStrip.note')}
      </span>
      <OutboundLink
        outboundTarget="github.com"
        campaign="oss"
        slot={APP_SLOTS.chatBanner}
        href={withUtm(
          'https://github.com/AleksNeStu/ai-real-estate-assistant#quick-start',
          { medium: 'app', campaign: 'oss', content: APP_SLOTS.chatBanner }
        )}
        className="hidden shrink-0 text-foreground transition-colors hover:underline sm:inline"
      >
        {t('demoStrip.cta')}
      </OutboundLink>
    </div>
  );
}
