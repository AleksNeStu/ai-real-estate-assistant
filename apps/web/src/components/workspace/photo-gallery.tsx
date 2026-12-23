'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Modal } from '@/components/ui/modal';
import type { ListingPhoto } from '@/lib/types';

import { Picture } from './listing-line';

/** The cover of a listing, and all of its photos one under another when asked for. */
export function PhotoGallery({
  title,
  photos,
  address,
}: {
  title: string;
  photos: ListingPhoto[];
  address: (photoId: string, size: 'small' | 'large') => string;
}) {
  const t = useTranslations('shortlist');
  const tCommon = useTranslations('common');
  const [open, setOpen] = useState(false);
  const [cover] = photos;

  if (!cover) return null;
  const nameOf = (photo: ListingPhoto, index: number) =>
    photo.kind === 'plan' ? t('plan') : t('photo', { number: index + 1 });

  return (
    <>
      <Picture
        src={address(cover.id, 'large')}
        alt={`${title}: ${nameOf(cover, 0)}`}
        width={cover.width}
        height={cover.height}
        className="aspect-4/3 h-auto w-full rounded-md bg-muted object-cover"
      />
      <Button
        variant="outline"
        className="self-start"
        onClick={() => setOpen(true)}
        aria-label={`${t('photos', { count: photos.length })}: ${title}`}
      >
        {t('photos', { count: photos.length })}
      </Button>
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title={<span className="break-words">{t('photosOf', { title })}</span>}
        closeLabel={tCommon('close')}
        className="max-w-4xl"
      >
        <ol className="m-0 flex list-none flex-col gap-6 p-0">
          {photos.map((photo, index) => (
            <li key={photo.id} className="flex flex-col gap-1.5">
              <Picture
                src={address(photo.id, 'large')}
                alt={`${title}: ${nameOf(photo, index)}`}
                width={photo.width}
                height={photo.height}
                className="h-auto w-full bg-muted"
              />
              <span className="text-label text-muted-foreground">{nameOf(photo, index)}</span>
            </li>
          ))}
        </ol>
      </Modal>
    </>
  );
}
