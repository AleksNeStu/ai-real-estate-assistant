/**
 * The archive an export makes: a workbook, and a folder of photos for each listing.
 *
 * It is opened here and not on the server. It can have hundreds of megabytes, and
 * only the parts that are needed are read from the disk: the workbook goes the way
 * of any other sheet, and each photo the way of any other photo.
 */

import type { PhotoKind } from '@/lib/types';

export interface ListingsArchive {
  sheet: File;
  /** The photos of each listing in their order, by the record key of the workbook. */
  photos: Map<string, ArchivedPhoto[]>;
}

export interface ArchivedPhoto {
  kind: PhotoKind;
  read: () => Promise<File>;
}

interface Entry {
  name: string;
  read: () => Promise<Blob>;
}

const END = 0x06054b50;
const ENTRY = 0x02014b50;
const END_SIZE = 22;
/** What an archive can say about itself after its end. */
const LONGEST_COMMENT = 0xffff;
const STORED = 0;
const DEFLATED = 8;

const PHOTO = /^photos\/(?:.*-)?([\w-]{36})\/\d+(-plan)?\.jpg$/;

const bytes = async (part: Blob) => new DataView(await new Response(part).arrayBuffer());

/** The list of files at the end of the archive. Nothing else of it is read. */
async function entriesOf(archive: Blob): Promise<Entry[]> {
  const tail = await bytes(archive.slice(-(END_SIZE + LONGEST_COMMENT)));
  let end = tail.byteLength - END_SIZE;
  while (end >= 0 && tail.getUint32(end, true) !== END) end -= 1;
  if (end < 0) throw new Error('This is no archive');

  const count = tail.getUint16(end + 10, true);
  const size = tail.getUint32(end + 12, true);
  const start = tail.getUint32(end + 16, true);
  const list = await bytes(archive.slice(start, start + size));
  const entries: Entry[] = [];
  let at = 0;
  for (let index = 0; index < count; index += 1) {
    if (list.getUint32(at, true) !== ENTRY) throw new Error('The archive is damaged');
    const method = list.getUint16(at + 10, true);
    const packed = list.getUint32(at + 20, true);
    const nameSize = list.getUint16(at + 28, true);
    const rest = list.getUint16(at + 30, true) + list.getUint16(at + 32, true);
    const offset = list.getUint32(at + 42, true);
    const name = new TextDecoder().decode(new Uint8Array(list.buffer, at + 46, nameSize));
    entries.push({ name, read: () => unpack(archive, offset, packed, method) });
    at += 46 + nameSize + rest;
  }
  return entries;
}

async function unpack(
  archive: Blob,
  offset: number,
  packed: number,
  method: number
): Promise<Blob> {
  const head = await bytes(archive.slice(offset, offset + 30));
  const start = offset + 30 + head.getUint16(26, true) + head.getUint16(28, true);
  const content = archive.slice(start, start + packed);
  if (method === STORED) return content;
  // Packed again by another program.
  if (method !== DEFLATED) throw new Error('The archive is packed in an unknown way');
  return new Response(content.stream().pipeThrough(new DecompressionStream('deflate-raw'))).blob();
}

/** Open the archive of an export. One without a workbook is none. */
export async function openArchive(file: File): Promise<ListingsArchive> {
  const entries = await entriesOf(file);
  const workbook = entries.find((entry) => /^[^/]+\.xlsx$/.test(entry.name));
  if (!workbook) throw new Error('The archive has no workbook');

  const photos: ListingsArchive['photos'] = new Map();
  for (const entry of [...entries].sort((a, b) => (a.name < b.name ? -1 : 1))) {
    const [, record, plan] = PHOTO.exec(entry.name) ?? [];
    if (!record) continue;
    const name = entry.name.split('/').pop() ?? '';
    photos.set(record, [
      ...(photos.get(record) ?? []),
      {
        kind: plan ? 'plan' : 'photo',
        read: async () => new File([await entry.read()], name, { type: 'image/jpeg' }),
      },
    ]);
  }
  return { sheet: new File([await workbook.read()], workbook.name), photos };
}
