'use client';

import { useEffect, useState } from 'react';
import { Play } from 'lucide-react';
import { useTranslations } from 'next-intl';

/**
 * The six seconds of the demo, on the landing.
 *
 * The clip is a build-time asset: the landing plays a file, it never calls
 * the model, so nothing here spends the deployment's key and the free tier
 * is not touched by the page.
 *
 * The poster carries the frame and the one teal action. The clip itself is
 * not in the page until the visitor asks for it - the file is fetched on the
 * click, so the landing keeps its budget on /en, and a visitor who never
 * clicks never downloads a megabyte.
 *
 * Where motion is not wanted the clip is still one click away, but it does
 * not loop and it carries its own controls. On a phone the clip is replaced
 * by a link into the live search: six seconds of a 1280px film shrunk to
 * 340px is not legible, and a master is never shrunk (Rule 386 clause 3).
 */

const CLIP_SRC = '/clips/demo-6s.mp4';
const POSTER_SRC = '/clips/poster.png';

export function DemoClip({ locale }: { locale: string }) {
  const t = useTranslations('landing');
  const [playing, setPlaying] = useState(false);
  const [reduced, setReduced] = useState(false);

  useEffect(() => {
    const query = window.matchMedia('(prefers-reduced-motion: reduce)');
    const apply = () => setReduced(query.matches);
    apply();
    query.addEventListener('change', apply);
    return () => query.removeEventListener('change', apply);
  }, []);

  return (
    <>
    <a
      href={`/${locale}/search`}
      className="inline-flex min-h-11 items-center text-app font-medium text-foreground hover:underline focus-visible:outline-2 focus-visible:outline-ring sm:hidden"
    >
      {t('demo.phoneLink')} →
    </a>
    <figure className="m-0 hidden flex-col gap-3 sm:flex">
      <div className="relative overflow-hidden rounded-xl border border-border bg-muted/40">
        <div className="aspect-[8/5] w-full">
          {playing ? (
            <video
              className="h-full w-full object-cover"
              src={CLIP_SRC}
              poster={POSTER_SRC}
              // Where motion is not wanted the visitor still gets the clip,
              // but on their terms: it starts when they press play (the
              // click above) and does not loop, and carries its own controls.
              autoPlay
              loop={!reduced}
              controls={reduced}
              muted
              playsInline
              aria-label={t('demo.clipAlt')}
            />
          ) : (
            <img
              src={POSTER_SRC}
              alt={t('demo.posterAlt')}
              className="h-full w-full object-cover"
              width={1280}
              height={800}
            />
          )}
        </div>

        {/* The play button is ink, not teal: the hero's search is the one
            teal action of the first view, and this clip sits next to it. */}
        {!playing ? (
          <button
            type="button"
            onClick={() => setPlaying(true)}
            aria-label={t('demo.play')}
            className="absolute inset-0 flex items-center justify-center rounded-xl focus-visible:outline-2 focus-visible:outline-ring"
          >
            <span className="flex h-14 w-14 items-center justify-center rounded-full bg-foreground text-background transition-transform hover:scale-105">
              <Play className="ml-0.5 h-6 w-6" aria-hidden="true" />
            </span>
          </button>
        ) : null}
      </div>

      {/* The routes are data, so they are in mono. */}
      <figcaption className="font-mono text-annot text-muted-foreground">
        /{locale}/search · /{locale}/chat
      </figcaption>
    </figure>
    </>
  );
}
