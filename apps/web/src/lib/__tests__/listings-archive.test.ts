/**
 * The browser opens the archive of an export itself.
 *
 * @jest-environment node
 */

import { deflateRawSync } from 'node:zlib';

import { openArchive } from '../listings-archive';

const STORED = 0;
const DEFLATED = 8;
const FIRST = '4988f2b5-9a7e-4bb3-930e-d5f2f4f89405';
const SECOND = '11111111-2222-3333-4444-555555555555';
const FILES: [string, string][] = [
  ['listings.xlsx', 'workbook'],
  [`photos/a-1-${FIRST}/02-plan.jpg`, 'plan'],
  [`photos/a-1-${FIRST}/01.jpg`, 'one'],
  [`photos/${SECOND}/01.jpg`, 'two'],
  ['photos/notes.txt', 'a note'],
];

/** An archive as the format describes it: each file with a head, then the list, then the end. */
function pack(files: [string, string][], method: number, comment = ''): Buffer {
  const parts: Buffer[] = [];
  const list: Buffer[] = [];
  let offset = 0;
  for (const [name, text] of files) {
    const content = method === DEFLATED ? deflateRawSync(text) : Buffer.from(text);
    const head = Buffer.alloc(30);
    head.writeUInt32LE(0x04034b50, 0);
    head.writeUInt16LE(name.length, 26);
    const line = Buffer.alloc(46);
    line.writeUInt32LE(0x02014b50, 0);
    line.writeUInt16LE(method, 10);
    line.writeUInt32LE(content.length, 20);
    line.writeUInt16LE(name.length, 28);
    line.writeUInt32LE(offset, 42);
    parts.push(head, Buffer.from(name), content);
    list.push(line, Buffer.from(name));
    offset += head.length + name.length + content.length;
  }
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(Buffer.concat(list).length, 12);
  end.writeUInt32LE(offset, 16);
  end.writeUInt16LE(comment.length, 20);
  return Buffer.concat([...parts, ...list, end, Buffer.from(comment)]);
}

const file = (content: Buffer) => new File([new Uint8Array(content)], 'listings.zip');

it.each([
  ['as it was written', pack(FILES, STORED)],
  ['packed again by another program', pack(FILES, DEFLATED, 'made elsewhere')],
])('has the workbook and the photos of each listing in order, %s', async (_how, archive) => {
  const { sheet, photos } = await openArchive(file(archive));

  expect(sheet.name).toBe('listings.xlsx');
  await expect(sheet.text()).resolves.toBe('workbook');
  expect([...photos.keys()].sort()).toEqual([SECOND, FIRST]);
  const first = photos.get(FIRST)!;
  expect(first.map((photo) => photo.kind)).toEqual(['photo', 'plan']);
  const [one, plan] = await Promise.all(first.map((photo) => photo.read()));
  expect([await one.text(), await plan.text()]).toEqual(['one', 'plan']);
  expect([one.name, one.type]).toEqual(['01.jpg', 'image/jpeg']);
});

it.each([
  ['nothing', Buffer.alloc(0)],
  ['a table', Buffer.from('miasto;cena')],
  ['an archive cut in half', pack(FILES, STORED).subarray(0, 300)],
  ['an archive without a workbook', pack(FILES.slice(1), STORED)],
  ['an archive packed in a way nobody knows', pack(FILES, 99)],
])('refuses %s', async (_what, content) => {
  await expect(openArchive(file(content))).rejects.toThrow();
});
