import { addPhoto, ApiError } from '@/lib/api';
import type { ListingsArchive } from '@/lib/listings-archive';

import { restorePhotos } from '../restore-photos';

/** Hundreds of photos follow their listings. The server sets the pace. */

jest.mock('@/lib/api', () => ({ ...jest.requireActual('@/lib/api'), addPhoto: jest.fn() }));

const photo = { kind: 'photo' as const, read: async () => new File(['x'], '01.jpg') };
const archive: ListingsArchive = {
  sheet: new File([''], 'a.xlsx'),
  photos: new Map([['old', [photo, photo, photo]]]),
};
const onProgress = jest.fn();
const refusal = (status: number, code?: string) =>
  new ApiError('x', status, undefined, undefined, code ? { code } : undefined);
const always = () => true;

beforeEach(() => {
  jest.resetAllMocks();
  jest.useFakeTimers();
  jest.mocked(addPhoto).mockResolvedValue({} as never);
});
afterEach(() => jest.useRealTimers());

it('waits when the server asks for time, and loses nothing', async () => {
  jest.mocked(addPhoto).mockRejectedValueOnce(refusal(429)).mockRejectedValueOnce(refusal(429));

  const run = restorePhotos(archive, { old: 'new' }, onProgress, always);
  await jest.advanceTimersByTimeAsync(20_000);

  await expect(run).resolves.toEqual({ added: 3, lost: 0 });
  expect(addPhoto).toHaveBeenCalledTimes(5);
  expect(onProgress).toHaveBeenLastCalledWith({ number: 3, all: 3 });
});

it('goes on after one that is refused, and stops when there is no room', async () => {
  jest
    .mocked(addPhoto)
    .mockRejectedValueOnce(refusal(422, 'not_a_photo'))
    .mockRejectedValueOnce(refusal(422, 'no_room'));

  await expect(restorePhotos(archive, { old: 'new' }, onProgress, always)).resolves.toEqual({
    added: 0,
    lost: 3,
  });
  expect(addPhoto).toHaveBeenCalledTimes(2);
});

it('sends nothing for a listing that was here, and stops when the page is left', async () => {
  await expect(restorePhotos(archive, {}, onProgress, always)).resolves.toEqual({
    added: 0,
    lost: 0,
  });
  await restorePhotos(archive, { old: 'new' }, onProgress, () => false);
  expect(addPhoto).not.toHaveBeenCalled();
});
