'use client';

import { useState } from 'react';
import { Heart } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { ApiError, reactToSharedProperty } from '@/lib/api';
import type { SharedShortlistItem } from '@/lib/types';

import { FailureNote, useFailure } from './failure';
import { useListingWords } from './listing-line';

/** The shortlist for the client: they read it and say what they like. */
export function SharedShortlistView({
  token,
  items,
}: {
  token: string;
  items: SharedShortlistItem[];
}) {
  return (
    <ul className="m-0 mt-6 grid list-none grid-cols-1 gap-4 p-0 md:grid-cols-2">
      {items.map((item) => (
        <li key={item.id}>
          <SharedProperty token={token} item={item} />
        </li>
      ))}
    </ul>
  );
}

function SharedProperty({ token, item }: { token: string; item: SharedShortlistItem }) {
  const t = useTranslations('shortlist');
  const words = useListingWords();
  const failure = useFailure();
  const [liked, setLiked] = useState(item.liked);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);

  const answer = async () => {
    setBusy(true);
    setFailed(null);
    try {
      setLiked((await reactToSharedProperty(token, item.id, !liked)).liked);
    } catch (error) {
      const gone = error instanceof ApiError && error.category === 'not_found';
      setFailed(gone ? t('missing') : failure(error));
    } finally {
      setBusy(false);
    }
  };

  const title = words.title(item);
  return (
    <Card className="flex h-full flex-col gap-1.5 p-4" data-testid="shared-listing">
      <h2 className="m-0 break-words text-body font-semibold text-foreground">{title}</h2>
      <p className="m-0 font-mono text-body font-semibold text-foreground">{words.price(item)}</p>
      <p className="m-0 break-words text-app text-muted-foreground">
        {[words.place(item), words.facts(item)].filter(Boolean).join(' · ')}
      </p>
      {item.description ? (
        <p className="m-0 mt-1 whitespace-pre-line break-words text-app text-foreground">
          {item.description}
        </p>
      ) : null}
      <div className="mt-auto flex flex-col items-start gap-2 pt-3">
        {/* The name stays the same and the pressed state says the answer. */}
        <Button
          variant={liked ? 'default' : 'outline'}
          onClick={answer}
          disabled={busy}
          aria-pressed={liked}
          aria-label={`${t('like')}: ${title}`}
        >
          <Heart
            className={liked ? 'mr-2 size-4 fill-current' : 'mr-2 size-4'}
            aria-hidden="true"
          />
          {t('like')}
        </Button>
        {liked ? (
          <span className="text-label text-muted-foreground" role="status">
            {t('told')}
          </span>
        ) : null}
        <FailureNote>{failed}</FailureNote>
      </div>
    </Card>
  );
}
