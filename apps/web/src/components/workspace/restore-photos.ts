import { addPhoto, ApiError } from '@/lib/api';
import type { ListingsArchive } from '@/lib/listings-archive';

/** The server takes so many photos a minute. The rest of a large archive waits. */
const WAIT = 5_000;
const TRIES = 24;
/** After these answers no photo will be taken. */
const FULL = new Set(['no_room', 'no_room_here']);

/** Send the photos of an archive to the listings that were added for it, in their order. */
export async function restorePhotos(
  archive: ListingsArchive,
  records: Record<string, string>,
  onProgress: (sending: { number: number; all: number }) => void,
  goOn: () => boolean
): Promise<{ added: number; lost: number }> {
  const waiting = Object.entries(records).flatMap(([record, id]) =>
    (archive.photos.get(record) ?? []).map((photo) => ({ id, photo }))
  );
  let added = 0;
  for (const [index, { id, photo }] of waiting.entries()) {
    if (!goOn()) break;
    onProgress({ number: index + 1, all: waiting.length });
    try {
      const file = await photo.read();
      await patiently(() => addPhoto(id, file, photo.kind), goOn);
      added += 1;
    } catch (error) {
      if (error instanceof ApiError && error.code && FULL.has(error.code)) break;
    }
  }
  return { added, lost: waiting.length - added };
}

async function patiently(send: () => Promise<unknown>, goOn: () => boolean): Promise<void> {
  for (let left = TRIES; ; left -= 1) {
    try {
      await send();
      return;
    } catch (error) {
      const later = error instanceof ApiError && error.category === 'rate_limit';
      if (!later || !left || !goOn()) throw error;
      await new Promise((done) => setTimeout(done, WAIT));
    }
  }
}
