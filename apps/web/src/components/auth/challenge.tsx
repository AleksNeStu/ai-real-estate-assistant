'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

import { useCapabilities } from '@/hooks/useCapabilities';

/**
 * The optional challenge against bots on the forms that send a letter.
 *
 * A deployment that has no key (`auth.challenge_site_key`) shows nothing and
 * loads nothing. One token answers one request, so every use brings a fresh
 * box. A click that comes before the box is solved waits for it.
 */
const SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
const PATIENCE_MS = 10_000;

type Turnstile = {
  render: (
    box: HTMLElement,
    options: { sitekey: string; callback: (token: string) => void; 'expired-callback': () => void }
  ) => string;
  remove: (id: string) => void;
};

const provider = (): Turnstile | undefined =>
  (window as unknown as { turnstile?: Turnstile }).turnstile;

let loading: Promise<void> | null = null;

function load(): Promise<void> {
  if (provider()) return Promise.resolve();
  loading ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = SCRIPT;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => {
      // The next form asks again.
      loading = null;
      script.remove();
      reject(new Error('the challenge did not load'));
    };
    document.head.append(script);
  });
  return loading;
}

function ChallengeBox({
  siteKey,
  onToken,
}: {
  siteKey: string;
  onToken: (token: string | null) => void;
}) {
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let id: string | undefined;
    let gone = false;
    load()
      .then(() => {
        if (gone || !box.current) return;
        id = provider()?.render(box.current, {
          sitekey: siteKey,
          callback: onToken,
          'expired-callback': () => onToken(null),
        });
      })
      // The server answers with a sentence when the token is missing.
      .catch(() => undefined);
    return () => {
      gone = true;
      if (id) provider()?.remove(id);
    };
  }, [siteKey, onToken]);

  return <div ref={box} data-testid="challenge" />;
}

export function useChallenge(): {
  /** Put it into the form, above the button. */
  challenge: ReactNode;
  /** The token for one request; undefined where none is asked for, or when it does not come. */
  solve: () => Promise<string | undefined>;
} {
  const { capabilities } = useCapabilities();
  const siteKey = capabilities?.auth?.challenge_site_key;
  const token = useRef<string | null>(null);
  const waiting = useRef<((token: string) => void) | null>(null);
  const [round, setRound] = useState(0);

  const onToken = useCallback((next: string | null) => {
    token.current = next;
    if (next) waiting.current?.(next);
  }, []);

  const solve = useCallback(async () => {
    if (!siteKey) return undefined;
    const answer =
      token.current ??
      (await new Promise<string | undefined>((resolve) => {
        const giveUp = setTimeout(() => resolve(undefined), PATIENCE_MS);
        waiting.current = (next) => {
          clearTimeout(giveUp);
          resolve(next);
        };
      }));
    waiting.current = null;
    token.current = null;
    setRound((n) => n + 1);
    return answer;
  }, [siteKey]);

  return {
    challenge: siteKey ? <ChallengeBox key={round} siteKey={siteKey} onToken={onToken} /> : null,
    solve,
  };
}
