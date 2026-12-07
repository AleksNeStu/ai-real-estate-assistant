'use client';

import { useEffect, useRef, useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { useTranslations } from 'next-intl';

/**
 * Copies the install commands.
 *
 * The block is a thing to run, so the commands are one press from the
 * clipboard. The state is announced to a screen reader, and a browser that
 * refuses the clipboard (an insecure context) leaves the button saying
 * nothing happened rather than claiming a copy it did not make.
 */
export function CopyButton({ text }: { text: string }) {
  const t = useTranslations('landing');
  const [copied, setCopied] = useState(false);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      return;
    }
    setCopied(true);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setCopied(false), 2000);
  }

  const Icon = copied ? Check : Copy;

  return (
    <button
      type="button"
      onClick={() => void copy()}
      className="inline-flex min-h-11 items-center gap-1.5 self-start text-label font-medium text-foreground hover:underline focus-visible:outline-2 focus-visible:outline-ring"
    >
      <Icon className="size-4" aria-hidden="true" />
      <span role="status">{copied ? t('exits.run.copied') : t('exits.run.copy')}</span>
    </button>
  );
}
