'use client';

import { useState } from 'react';
import { ArrowLeft, ArrowRight, Trash2 } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { addPhoto, ApiError, arrangePhotos, deletePhoto, photoAddress } from '@/lib/api';
import type { AgentProperty, ListingPhoto, PhotoKind } from '@/lib/types';

import { FailureNote } from './failure';
import { Field } from './fields';
import { Picture } from './listing-line';

const REASONS = new Set([
  'photo_too_large',
  'not_a_photo',
  'too_many_pixels',
  'too_many_photos',
  'no_room',
  'no_room_here',
]);

/** A request larger than the server takes is cut off without a word of why. */
const LARGEST = 20 * 1024 * 1024;

/**
 * The photos of a listing. Each change is saved as it is made, and a photo that
 * could not be taken in does not stop the ones after it.
 */
export function ListingPhotos({
  listing,
  onChange,
}: {
  listing: AgentProperty;
  onChange: (photos: ListingPhoto[]) => void;
}) {
  const t = useTranslations('workspace.photos');
  const [photos, setPhotos] = useState(listing.photos);
  const [sending, setSending] = useState<{ number: number; all: number } | null>(null);
  const [refused, setRefused] = useState<string[]>([]);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const keep = (next: ListingPhoto[]) => {
    setPhotos(next);
    onChange(next);
  };

  const send = async (input: HTMLInputElement, kind: PhotoKind) => {
    const files = [...(input.files ?? [])];
    setRefused([]);
    setFailed(null);
    let now = photos;
    for (const [index, file] of files.entries()) {
      setSending({ number: index + 1, all: files.length });
      try {
        if (file.size > LARGEST) {
          throw new ApiError('', 413, undefined, undefined, { code: 'photo_too_large' });
        }
        now = [...now, await addPhoto(listing.id, file, kind)];
        keep(now);
      } catch (error) {
        const code = error instanceof ApiError ? error.code : undefined;
        const reason = t(`reasons.${code && REASONS.has(code) ? code : 'other'}`);
        setRefused((before) => [...before, t('failed', { name: file.name, reason })]);
      }
    }
    setSending(null);
    // The same file can be chosen again.
    input.value = '';
  };

  const change = async (request: () => Promise<ListingPhoto[]>) => {
    setBusy(true);
    setFailed(null);
    try {
      keep(await request());
    } catch (error) {
      setFailed(error);
    } finally {
      setBusy(false);
    }
  };

  const move = (from: number, to: number) => {
    const ids = photos.map((photo) => photo.id);
    ids.splice(to, 0, ...ids.splice(from, 1));
    void change(() => arrangePhotos(listing.id, ids));
  };

  const remove = (gone: ListingPhoto) =>
    void change(async () => {
      await deletePhoto(listing.id, gone.id);
      return photos.filter((photo) => photo.id !== gone.id);
    });

  const waiting = busy || sending !== null;
  const picker = (kind: PhotoKind, label: string) => (
    <Field id={`add-${kind}`} label={label}>
      <Input
        id={`add-${kind}`}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        multiple={kind === 'photo'}
        disabled={waiting}
        aria-describedby="photos-hint"
        onChange={(event) => void send(event.currentTarget, kind)}
      />
    </Field>
  );

  return (
    <section
      className="flex flex-col gap-3 border-t border-border pt-4"
      aria-labelledby="photos-title"
    >
      <h3 id="photos-title" className="m-0 text-body font-semibold text-foreground">
        {t('title')}
      </h3>
      <p id="photos-hint" className="m-0 text-label text-muted-foreground">
        {t('hint')}
      </p>
      {photos.length ? (
        <ol className="m-0 grid list-none grid-cols-2 gap-3 p-0 sm:grid-cols-3">
          {photos.map((photo, index) => {
            const name = photo.kind === 'plan' ? t('plan') : t('photo', { number: index + 1 });
            return (
              <li
                key={photo.id}
                className="flex min-w-0 flex-col gap-1"
                data-testid="listing-photo"
              >
                <Picture
                  src={photoAddress(listing.id, photo.id)}
                  alt=""
                  width={photo.width}
                  height={photo.height}
                  className="aspect-4/3 h-auto w-full rounded-md bg-muted object-cover"
                />
                <span className="text-label text-muted-foreground">
                  {index === 0 ? t('cover') : name}
                </span>
                <div className="flex">
                  <Button
                    variant="ghost"
                    size="icon"
                    disabled={waiting || index === 0}
                    onClick={() => move(index, index - 1)}
                    aria-label={t('earlier', { photo: name })}
                  >
                    <ArrowLeft className="size-4" aria-hidden="true" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    disabled={waiting || index === photos.length - 1}
                    onClick={() => move(index, index + 1)}
                    aria-label={t('later', { photo: name })}
                  >
                    <ArrowRight className="size-4" aria-hidden="true" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    disabled={waiting}
                    onClick={() => remove(photo)}
                    aria-label={t('remove', { photo: name })}
                  >
                    <Trash2 className="size-4" aria-hidden="true" />
                  </Button>
                </div>
              </li>
            );
          })}
        </ol>
      ) : null}
      <div className="grid gap-3 sm:grid-cols-2">
        {picker('photo', t('add'))}
        {picker('plan', t('addPlan'))}
      </div>
      <p className="m-0 text-app text-foreground empty:hidden" role="status">
        {sending ? t('sending', sending) : null}
      </p>
      {refused.length ? (
        <ul className="m-0 list-none p-0 text-app text-destructive" role="alert">
          {refused.map((line) => (
            <li key={line} className="break-words">
              {line}
            </li>
          ))}
        </ul>
      ) : null}
      <FailureNote error={failed} />
    </section>
  );
}
