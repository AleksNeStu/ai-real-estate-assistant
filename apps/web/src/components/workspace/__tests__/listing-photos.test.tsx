import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { addPhoto, ApiError, arrangePhotos, deletePhoto } from '@/lib/api';
import { checkA11y } from '@/lib/axe-helper';
import type { AgentProperty, ListingPhoto } from '@/lib/types';

import { ListingPhotos } from '../listing-photos';

/** Photos are sent one after another, put in order, and deleted; each step is saved. */

jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  addPhoto: jest.fn(),
  arrangePhotos: jest.fn(),
  deletePhoto: jest.fn(),
}));

const photo = (id: string, kind: ListingPhoto['kind'] = 'photo'): ListingPhoto => ({
  id,
  kind,
  width: 800,
  height: 600,
});
const listing: AgentProperty = { id: 'p1', photos: [photo('a'), photo('b', 'plan')] };
const onChange = jest.fn();
const file = (name: string) => new File(['x'], name, { type: 'image/jpeg' });

beforeEach(() => jest.resetAllMocks());

it('shows the photos in their order, the first as the cover', async () => {
  const { container } = render(<ListingPhotos listing={listing} onChange={onChange} />);

  const [first, second] = screen.getAllByTestId('listing-photo');
  expect(first).toHaveTextContent('Cover');
  expect(second).toHaveTextContent('Floor plan');
  // Its name is written under it.
  expect(within(first).getByRole('presentation')).toHaveAttribute(
    'src',
    '/api/v1/me/properties/p1/photos/a?size=small'
  );
  expect(within(first).getByRole('button', { name: 'Move earlier: Photo 1' })).toBeDisabled();
  expect(within(second).getByRole('button', { name: 'Move later: Floor plan' })).toBeDisabled();
  await checkA11y(container);
});

it('takes the good ones in and names the one that is none', async () => {
  jest
    .mocked(addPhoto)
    .mockResolvedValueOnce(photo('c'))
    .mockRejectedValueOnce(new ApiError('x', 422, undefined, undefined, { code: 'not_a_photo' }))
    .mockRejectedValueOnce(new ApiError('x', 500))
    .mockResolvedValueOnce(photo('d'));
  render(<ListingPhotos listing={listing} onChange={onChange} />);

  fireEvent.change(screen.getByLabelText('Add photos'), {
    target: { files: ['1.jpg', '2.heic', '3.jpg', '4.jpg'].map(file) },
  });

  expect(await screen.findByText('2.heic: not a JPEG, PNG or WebP')).toBeInTheDocument();
  expect(await screen.findByText('3.jpg: could not be sent')).toBeInTheDocument();
  await waitFor(() => expect(screen.getAllByTestId('listing-photo')).toHaveLength(4));
  await waitFor(() => expect(screen.getByLabelText('Add photos')).toBeEnabled());
  expect(onChange).toHaveBeenLastCalledWith([...listing.photos, photo('c'), photo('d')]);
});

it('sends a floor plan as one', async () => {
  jest.mocked(addPhoto).mockResolvedValue(photo('c', 'plan'));
  render(<ListingPhotos listing={{ ...listing, photos: [] }} onChange={onChange} />);
  const plan = file('rzut.png');

  fireEvent.change(screen.getByLabelText('Add a floor plan'), { target: { files: [plan] } });

  await waitFor(() => expect(onChange).toHaveBeenCalledWith([photo('c', 'plan')]));
  expect(addPhoto).toHaveBeenCalledWith('p1', plan, 'plan');
});

it('puts them in another order, and keeps the old one when that fails', async () => {
  jest.mocked(arrangePhotos).mockResolvedValueOnce([photo('b', 'plan'), photo('a')]);
  render(<ListingPhotos listing={listing} onChange={onChange} />);
  fireEvent.click(screen.getByRole('button', { name: 'Move later: Photo 1' }));

  await waitFor(() => expect(arrangePhotos).toHaveBeenCalledWith('p1', ['b', 'a']));
  await waitFor(() =>
    expect(screen.getByRole('button', { name: /earlier: Photo 2/ })).toBeEnabled()
  );

  jest.mocked(arrangePhotos).mockRejectedValueOnce(new ApiError('x', 0));
  fireEvent.click(screen.getByRole('button', { name: 'Move earlier: Photo 2' }));
  expect(await screen.findByRole('alert')).toBeInTheDocument();
  expect(onChange).toHaveBeenCalledTimes(1);
});

it('deletes one and keeps the others', async () => {
  jest.mocked(deletePhoto).mockResolvedValue(undefined);
  render(<ListingPhotos listing={listing} onChange={onChange} />);

  fireEvent.click(screen.getByRole('button', { name: 'Delete: Photo 1' }));

  await waitFor(() => expect(screen.getAllByTestId('listing-photo')).toHaveLength(1));
  expect(deletePhoto).toHaveBeenCalledWith('p1', 'a');
  expect(onChange).toHaveBeenCalledWith([photo('b', 'plan')]);
});
