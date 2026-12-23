import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { useAuth } from '@/contexts/AuthContext';
import {
  addPhoto,
  ApiError,
  becomeAgent,
  createOwnProperty,
  createShortlist,
  deleteOwnProperty,
  getAgency,
  importOwnProperties,
  listOwnProperties,
  listShortlists,
  previewSheet,
  updateOwnProperty,
} from '@/lib/api';
import { checkA11y } from '@/lib/axe-helper';
import { openArchive } from '@/lib/listings-archive';
import type { AgentProperty, SheetPreview } from '@/lib/types';

import { WorkspaceView } from '../workspace-view';

/**
 * The desk of an agent: a sheet comes in, a listing is corrected, some are
 * picked for a client.
 */

const push = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push }),
  usePathname: () => '/en/workspace',
}));
jest.mock('@/contexts/AuthContext', () => ({ useAuth: jest.fn() }));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  addPhoto: jest.fn(),
  becomeAgent: jest.fn(),
  createOwnProperty: jest.fn(),
  createShortlist: jest.fn(),
  deleteOwnProperty: jest.fn(),
  getAgency: jest.fn(),
  importOwnProperties: jest.fn(),
  listOwnProperties: jest.fn(),
  listShortlists: jest.fn(),
  previewSheet: jest.fn(),
  updateOwnProperty: jest.fn(),
}));

jest.mock('@/lib/listings-archive', () => ({ openArchive: jest.fn() }));

const refreshUser = jest.fn();
const signedIn = (role: string) =>
  jest.mocked(useAuth).mockReturnValue({ user: { role }, refreshUser } as never);

const flat: AgentProperty = {
  id: 'p1',
  reference: 'A-1',
  title: 'Bright flat',
  city: 'Kraków',
  address: 'Długa 5',
  property_type: 'apartment',
  listing_type: 'sale',
  price: 549_000,
  currency: 'PLN',
  area_sqm: 54.5,
  rooms: 3,
  floor: 0,
  has_balcony: true,
  photos: [],
};
const house: AgentProperty = {
  id: 'p2',
  city: 'Łódź',
  property_type: 'apartment',
  listing_type: 'rent',
  price: 4_000,
  photos: [],
};
const cities = ['Kraków', 'Łódź'];
const nothing = { items: [], total: 0, cities: [] };

/** What the sheet of these tests is read as. */
const seen: SheetPreview = {
  columns: [
    { index: 0, header: 'miasto', field: 'city', samples: ['Kraków'] },
    { index: 1, header: 'Kosten', field: null, samples: ['500000'] },
  ],
  rows: 3,
  new: 2,
  known: 1,
  changed: 0,
  errors: [],
  unclear: [],
};

beforeEach(() => {
  jest.resetAllMocks();
  signedIn('agent');
  jest.mocked(getAgency).mockResolvedValue({ my_role: null } as never);
  jest.mocked(listOwnProperties).mockResolvedValue({ items: [flat, house], total: 2, cities });
  jest.mocked(listShortlists).mockResolvedValue({ items: [], total: 0 });
  jest.mocked(previewSheet).mockResolvedValue(seen);
});

const file = new File(['miasto;cena\n'], 'oferty.csv', { type: 'text/csv' });

async function chooseSheet() {
  fireEvent.click(await screen.findByRole('button', { name: 'Import a spreadsheet' }));
  fireEvent.change(screen.getByLabelText('File'), { target: { files: [file] } });
  return screen.findByTestId('import-preview');
}

it('shows each listing with what it costs, where it is and what it has', async () => {
  const { container } = render(<WorkspaceView />);

  const [first, second] = await screen.findAllByTestId('own-listing');
  expect(first).toHaveTextContent('Bright flat');
  expect(first).toHaveTextContent('PLN 549,000');
  expect(first).toHaveTextContent('Długa 5, Kraków · 3 rooms · 54.5 m² · ground floor · balcony');
  expect(second).toHaveTextContent('PLN 4,000 /mo');
  await checkA11y(container);
});

it('starts an empty desk with the sheet', async () => {
  jest.mocked(listOwnProperties).mockResolvedValue(nothing);
  render(<WorkspaceView />);

  expect(await screen.findByText('No listings yet')).toBeInTheDocument();
  expect(screen.getAllByRole('button', { name: 'Import a spreadsheet' })).toHaveLength(1);
});

it('shows what a sheet would bring, and brings it when told to', async () => {
  jest.mocked(previewSheet).mockResolvedValue({
    ...seen,
    errors: [{ row: 5, field: 'city', reason: 'missing' }],
    unclear: [{ row: 3, field: 'has_balcony', reason: 'unreadable' }],
  });
  jest.mocked(importOwnProperties).mockResolvedValue({
    imported: 2,
    updated: 0,
    already_there: 1,
    errors: [{ row: 5, field: 'city', reason: 'missing' }],
    unclear: [{ row: 3, field: 'has_balcony', reason: 'unreadable' }],
    ignored_columns: ['Kosten'],
    records: {},
  });
  const { container } = render(<WorkspaceView />);

  const preview = await chooseSheet();
  expect(preview).toHaveTextContent('2 new listings · 1 is here already');
  expect(preview).toHaveTextContent('Row 5: City — missing');
  expect(preview).toHaveTextContent('Row 3: Balcony — cannot be read');
  expect(preview).toHaveTextContent('Columns left out: Kosten');
  expect(importOwnProperties).not.toHaveBeenCalled();
  await checkA11y(container);
  fireEvent.click(screen.getByRole('button', { name: 'Import' }));

  const result = await screen.findByTestId('import-result');
  const answers = { listing_type: 'sale', property_type: '', currency: 'PLN', mapping: undefined };
  expect(importOwnProperties).toHaveBeenCalledWith(file, answers, false);
  expect(result).toHaveTextContent('2 listings added');
  expect(result).toHaveTextContent('1 was here before');
  expect(result).toHaveTextContent('Row 5: City — missing');
  expect(result).toHaveTextContent('1 cell could not be read');
  expect(result).toHaveTextContent('Columns left out: Kosten');
  expect(listOwnProperties).toHaveBeenCalledTimes(2);

  fireEvent.click(within(result).getByRole('button', { name: 'Import another file' }));
  expect(screen.getByLabelText('File')).toBeInTheDocument();
  expect(screen.queryByTestId('import-preview')).not.toBeInTheDocument();
});

it('asks which column is the city, and gives a fact to one column only', async () => {
  const [city, price] = seen.columns;
  jest.mocked(previewSheet).mockResolvedValueOnce({
    ...seen,
    columns: [
      { ...city, header: 'Ort', field: null },
      { ...price, field: 'title' },
    ],
    new: 0,
    known: 0,
  });
  render(<WorkspaceView />);

  const preview = await chooseSheet();
  expect(within(preview).getByRole('alert')).toHaveTextContent('Choose the column with the city');
  expect(screen.getByRole('button', { name: 'Import' })).toBeDisabled();
  expect(preview).toHaveTextContent('500000');
  fireEvent.change(within(preview).getByLabelText('What the column Ort holds'), {
    target: { value: 'city' },
  });
  await waitFor(() => expect(screen.getByRole('button', { name: 'Import' })).toBeEnabled());
  expect(jest.mocked(previewSheet).mock.lastCall?.[1].mapping).toEqual({ 0: 'city', 1: 'title' });

  fireEvent.change(within(preview).getByLabelText('What the column Kosten holds'), {
    target: { value: 'city' },
  });
  await waitFor(() =>
    expect(jest.mocked(previewSheet).mock.lastCall?.[1].mapping).toEqual({ 0: null, 1: 'city' })
  );
});

it('keeps every choice, however fast they are made, and asks once', async () => {
  render(<WorkspaceView />);
  const preview = await chooseSheet();
  for (const [column, field] of [
    ['miasto', 'district'],
    ['Kosten', 'price'],
    ['miasto', 'city'],
  ]) {
    fireEvent.change(within(preview).getByLabelText(`What the column ${column} holds`), {
      target: { value: field },
    });
  }

  expect(within(preview).getByLabelText('What the column Kosten holds')).toHaveValue('price');
  expect(screen.getByRole('button', { name: 'Import' })).toBeDisabled();
  await waitFor(() => expect(screen.getByRole('button', { name: 'Import' })).toBeEnabled());
  expect(previewSheet).toHaveBeenCalledTimes(2);
  expect(jest.mocked(previewSheet).mock.lastCall?.[1].mapping).toEqual({ 0: 'city', 1: 'price' });
});

it('changes the listings that are here only when it is asked to', async () => {
  jest.mocked(previewSheet).mockResolvedValue({ ...seen, new: 0, known: 3, changed: 2 });
  jest.mocked(importOwnProperties).mockResolvedValue({
    imported: 0,
    updated: 2,
    already_there: 1,
    errors: [],
    unclear: [],
    ignored_columns: [],
    records: {},
  });
  render(<WorkspaceView />);
  await chooseSheet();
  expect(screen.getByRole('button', { name: 'Import' })).toBeDisabled();

  fireEvent.click(screen.getByLabelText(/Also change 2 listings that are here/));
  fireEvent.click(screen.getByRole('button', { name: 'Import' }));

  expect(await screen.findByTestId('import-result')).toHaveTextContent('2 listings changed');
  expect(jest.mocked(importOwnProperties).mock.lastCall?.[2]).toBe(true);
  expect(listOwnProperties).toHaveBeenCalledTimes(2);
});

it('looks at the sheet again when an answer changes, and forgets a late answer', async () => {
  let late: (preview: SheetPreview) => void = () => {};
  jest.mocked(previewSheet).mockReturnValueOnce(new Promise((done) => (late = done)));
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Import a spreadsheet' }));
  fireEvent.change(screen.getByLabelText('File'), { target: { files: [file] } });
  expect(await screen.findByText('Reading the file...')).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText('The offers are'), { target: { value: 'rent' } });
  expect(await screen.findByText(/2 new listings/)).toBeInTheDocument();
  await act(async () => late({ ...seen, new: 9 }));

  expect(screen.queryByText(/9 new listings/)).not.toBeInTheDocument();
  expect(jest.mocked(previewSheet).mock.lastCall?.[1].listing_type).toBe('rent');
});

it('names every row that does not come in, the first ones at once', async () => {
  const errors = Array.from({ length: 12 }, (_, row) => ({
    row: row + 2,
    field: 'price',
    reason: 'unreadable',
  }));
  jest.mocked(previewSheet).mockResolvedValue({ ...seen, errors });
  render(<WorkspaceView />);

  const preview = await chooseSheet();
  expect(within(preview).getAllByText(/^Row/)).toHaveLength(10);
  fireEvent.click(within(preview).getByRole('button', { name: 'Show all (12)' }));
  expect(within(preview).getAllByText(/^Row/)).toHaveLength(12);
});

it.each([
  [new ApiError('x', 422, undefined, undefined, { code: 'too_many_rows' }), /more than 2,000 rows/],
  [new ApiError('x', 500), /could not answer this request/],
])('says why a sheet was refused', async (error, words) => {
  jest.mocked(previewSheet).mockRejectedValue(error);
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Import a spreadsheet' }));
  fireEvent.change(screen.getByLabelText('File'), { target: { files: [file] } });

  expect(await screen.findByRole('alert')).toHaveTextContent(words);
  expect(screen.getByRole('button', { name: 'Import' })).toBeDisabled();
});

it('says why nothing was brought', async () => {
  const full = new ApiError('x', 422, undefined, undefined, { code: 'account_full' });
  jest.mocked(importOwnProperties).mockRejectedValue(full);
  render(<WorkspaceView />);
  await chooseSheet();
  fireEvent.click(screen.getByRole('button', { name: 'Import' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('An account holds up to 2,000');
});

it('brings an archive back, the photos after their listings', async () => {
  const sheet = new File(['x'], 'listings.xlsx');
  const photo = (name: string, kind: 'photo' | 'plan') => ({
    kind,
    read: async () => new File(['x'], name),
  });
  jest.mocked(openArchive).mockResolvedValue({
    sheet,
    photos: new Map([
      ['old-1', [photo('01.jpg', 'photo'), photo('02-plan.jpg', 'plan')]],
      ['old-2', [photo('here.jpg', 'photo')]],
    ]),
  });
  jest.mocked(importOwnProperties).mockResolvedValue({
    imported: 1,
    updated: 0,
    already_there: 1,
    errors: [],
    unclear: [],
    ignored_columns: [],
    records: { 'old-1': 'new-1' },
  });
  jest
    .mocked(addPhoto)
    .mockResolvedValueOnce({} as never)
    .mockRejectedValueOnce(new Error('x'));
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Import a spreadsheet' }));
  const zip = new File(['PK'], 'listings-2026-12-23.ZIP');
  fireEvent.change(screen.getByLabelText('File'), { target: { files: [zip] } });

  expect(await screen.findByTestId('import-preview')).toHaveTextContent('3 photos in the archive');
  expect(jest.mocked(previewSheet).mock.lastCall?.[0]).toBe(sheet);
  fireEvent.click(screen.getByRole('button', { name: 'Import' }));

  const result = await screen.findByTestId('import-result');
  expect(result).toHaveTextContent('1 photo came back');
  expect(result).toHaveTextContent('1 photo could not be brought back');
  expect(jest.mocked(addPhoto).mock.calls.map(([id, sent, kind]) => [id, sent.name, kind])).toEqual(
    [
      ['new-1', '01.jpg', 'photo'],
      ['new-1', '02-plan.jpg', 'plan'],
    ]
  );
});

it('says when an archive or a sheet cannot be taken', async () => {
  jest.mocked(openArchive).mockRejectedValue(new Error('damaged'));
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Import a spreadsheet' }));
  const choose = (chosen: File) =>
    fireEvent.change(screen.getByLabelText('File'), { target: { files: [chosen] } });

  choose(new File([''], 'a.zip'));
  expect(await screen.findByRole('alert')).toHaveTextContent('The file cannot be read');
  const large = new File([''], 'a.csv');
  Object.defineProperty(large, 'size', { value: 21 * 1024 * 1024 });
  choose(large);
  await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('larger than 20 MB'));
  expect(previewSheet).not.toHaveBeenCalled();
});

it('takes the listings out in a file the browser fetches', async () => {
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Export' }));

  for (const [name, format] of [
    ['Spreadsheet (XLSX)', 'xlsx'],
    ['Table (CSV)', 'csv'],
    ['Spreadsheet and all photos (ZIP)', 'zip'],
  ]) {
    const link = screen.getByRole('link', { name });
    expect(link).toHaveAttribute('href', `/api/v1/me/properties/export?format=${format}`);
    expect(link).toHaveAttribute('download');
  }
});

it('adds a listing by hand, and offers its photos once it is saved', async () => {
  const created = { ...house, id: 'p3', city: 'Gdynia', property_type: 'house' };
  jest.mocked(createOwnProperty).mockResolvedValue(created);
  const { container } = render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Add a listing' }));
  expect(screen.queryByText('Photos and floor plan')).not.toBeInTheDocument();
  const inForm = within(screen.getByLabelText('Title').closest('form')!);
  for (const [name, value] of [
    ['City', ' Gdynia '],
    ['Property type', 'house'],
    ['Offer', 'rent'],
    ['Price', '4000'],
    ['Garden', 'no'],
    ['Energy class', 'B'],
    ['What a client sees of the address', 'street'],
  ]) {
    fireEvent.change(inForm.getByLabelText(name), { target: { value } });
  }
  fireEvent.click(screen.getByRole('button', { name: 'Save' }));

  expect(await screen.findByText('Photos and floor plan')).toBeInTheDocument();
  expect(createOwnProperty).toHaveBeenCalledWith({
    city: 'Gdynia',
    property_type: 'house',
    listing_type: 'rent',
    price: 4000,
    currency: 'PLN',
    has_garden: false,
    energy_rating: 'B',
    location_precision: 'street',
  });
  expect(listOwnProperties).toHaveBeenCalledTimes(2);
  await checkA11y(container);
});

it('says that a number is taken, and keeps the form', async () => {
  const taken = new ApiError('x', 409, undefined, undefined, { code: 'reference_taken' });
  jest.mocked(updateOwnProperty).mockRejectedValue(taken);
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Edit: Bright flat' }));
  fireEvent.change(screen.getByLabelText('Number'), { target: { value: 'A-2' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('Another of your listings has this');
  expect(screen.getByLabelText('Number')).toHaveValue('A-2');
});

it('confirms a listing today', async () => {
  jest.mocked(updateOwnProperty).mockResolvedValue(flat);
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Edit: Bright flat' }));
  fireEvent.click(screen.getByRole('button', { name: 'Today' }));
  fireEvent.click(screen.getByRole('button', { name: 'Save' }));

  await waitFor(() => expect(updateOwnProperty).toHaveBeenCalled());
  const [, change] = jest.mocked(updateOwnProperty).mock.calls[0];
  expect(change.confirmed_on).toMatch(/^\d{4}-\d{2}-\d{2}$/);
});

it('deletes a listing after a question, and it is chosen no more', async () => {
  jest.mocked(deleteOwnProperty).mockResolvedValue(undefined);
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByLabelText('Bright flat'));
  fireEvent.click(screen.getByRole('button', { name: 'Edit: Bright flat' }));
  fireEvent.click(screen.getByRole('button', { name: 'Delete the listing' }));
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
  expect(deleteOwnProperty).not.toHaveBeenCalled();

  jest.mocked(listOwnProperties).mockResolvedValue({ items: [house], total: 1, cities: ['Łódź'] });
  fireEvent.click(screen.getByRole('button', { name: 'Delete the listing' }));
  fireEvent.click(screen.getByRole('button', { name: 'Delete for good' }));

  await waitFor(() => expect(screen.queryByText('Bright flat')).not.toBeInTheDocument());
  expect(deleteOwnProperty).toHaveBeenCalledWith('p1');
  expect(screen.queryByText('1 listing chosen')).not.toBeInTheDocument();
  expect(listShortlists).toHaveBeenCalledTimes(2);
});

it('says which listings nobody has checked for a month', async () => {
  const ago = (days: number) => new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10);
  jest.mocked(listOwnProperties).mockResolvedValue({
    items: [
      { ...flat, confirmed_on: ago(45) },
      { ...house, confirmed_on: ago(3) },
    ],
    total: 2,
    cities,
  });
  render(<WorkspaceView />);

  const [first, second] = await screen.findAllByTestId('own-listing');
  expect(first).toHaveTextContent('not confirmed for 45 days');
  expect(second).not.toHaveTextContent('not confirmed');
});

it('narrows the list down, and says how many filters do it', async () => {
  render(<WorkspaceView />);
  const search = within(await screen.findByRole('search'));
  fireEvent.click(search.getByText('Filters'));
  fireEvent.change(search.getByLabelText('City'), { target: { value: 'Łódź' } });
  fireEvent.change(search.getByLabelText('Price to'), { target: { value: '5000' } });
  fireEvent.submit(screen.getByRole('search'));

  await waitFor(() =>
    expect(listOwnProperties).toHaveBeenLastCalledWith(
      { city: 'Łódź', max_price: '5000', currency: 'PLN' },
      0
    )
  );
  expect(search.getByText('Filters (2)')).toBeInTheDocument();
  fireEvent.click(search.getByRole('button', { name: 'Clear' }));
  await waitFor(() => expect(listOwnProperties).toHaveBeenLastCalledWith({ currency: 'PLN' }, 0));
  expect(search.getByText('Filters')).toBeInTheDocument();
});

it('sends only what the agent changed', async () => {
  jest.mocked(updateOwnProperty).mockResolvedValue({ ...flat, price: 530_000, floor: null });
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Edit: Bright flat' }));
  fireEvent.change(screen.getByLabelText('Price'), { target: { value: '530000' } });
  fireEvent.change(screen.getByLabelText('Floor'), { target: { value: '' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save' }));

  expect(await screen.findByText('PLN 530,000')).toBeInTheDocument();
  expect(updateOwnProperty).toHaveBeenCalledWith('p1', { price: 530_000, floor: null });
  expect(screen.queryByLabelText('Price')).not.toBeInTheDocument();
});

it('asks for nothing when nothing was changed, and keeps the form when saving fails', async () => {
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Edit: Bright flat' }));
  fireEvent.click(screen.getByRole('button', { name: 'Save' }));
  await waitFor(() => expect(screen.queryByLabelText('Price')).not.toBeInTheDocument());
  expect(updateOwnProperty).not.toHaveBeenCalled();

  jest.mocked(updateOwnProperty).mockRejectedValue(new ApiError('x', 0));
  fireEvent.click(screen.getByRole('button', { name: 'Edit: Bright flat' }));
  fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'New words' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save' }));
  expect(await screen.findByRole('alert')).toBeInTheDocument();
  expect(screen.getByLabelText('Title')).toHaveValue('New words');
});

it('makes a shortlist of the listings that were picked', async () => {
  jest.mocked(createShortlist).mockResolvedValue({ id: 's1' } as never);
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByLabelText('Łódź'));
  fireEvent.click(screen.getByLabelText('Bright flat'));
  fireEvent.click(screen.getByLabelText('Łódź'));
  expect(screen.getByText('1 listing chosen')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Create a shortlist' }));
  fireEvent.change(screen.getByLabelText('Who is it for?'), { target: { value: ' Ewa ' } });
  fireEvent.click(screen.getByRole('button', { name: 'Create' }));

  await waitFor(() => expect(push).toHaveBeenCalledWith('/en/workspace/shortlists/s1'));
  expect(createShortlist).toHaveBeenCalledWith({ name: 'Ewa', property_ids: ['p1'] });
});

it('finds a listing and shows the rest of a long list', async () => {
  jest.mocked(listOwnProperties).mockResolvedValue({ items: [flat], total: 2, cities });
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Show more (1 left)' }));
  await waitFor(() => expect(listOwnProperties).toHaveBeenLastCalledWith({}, 1));

  jest.mocked(listOwnProperties).mockResolvedValue({ items: [], total: 0, cities });
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'Gdynia' } });
  fireEvent.submit(screen.getByRole('search'));
  expect(await screen.findByText('Nothing matches this search.')).toBeInTheDocument();
  expect(listOwnProperties).toHaveBeenLastCalledWith({ q: 'Gdynia', currency: 'PLN' }, 0);
});

it('lists the shortlists with what the clients said', async () => {
  jest.mocked(listShortlists).mockResolvedValue({
    items: [
      { id: 's1', name: 'Ewa', shared: true, property_count: 3, liked_count: 1, created_at: '' },
    ],
    total: 1,
  });
  render(<WorkspaceView />);

  const line = await screen.findByRole('link', { name: /Ewa/ });
  expect(line).toHaveTextContent('3 listings · 1 liked · link is on');
  expect(line).toHaveAttribute('href', '/en/workspace/shortlists/s1');
});

it('says that the shortlists could not be read, and reads them again', async () => {
  jest.mocked(listShortlists).mockRejectedValueOnce(new ApiError('x', 500));
  render(<WorkspaceView />);
  const section = await screen.findByRole('region', { name: 'Shortlists' });
  expect(within(section).getByRole('alert')).toBeInTheDocument();

  jest.mocked(listShortlists).mockResolvedValue({
    items: [
      { id: 's1', name: 'Ewa', shared: false, property_count: 1, liked_count: 0, created_at: '' },
    ],
    total: 1,
  });
  fireEvent.click(within(section).getByRole('button', { name: 'Retry' }));

  expect(await screen.findByRole('link', { name: /Ewa/ })).toHaveTextContent('no link');
  expect(within(section).queryByRole('alert')).not.toBeInTheDocument();
});

it('offers to try again when the server is silent', async () => {
  jest.mocked(listOwnProperties).mockRejectedValueOnce(new ApiError('x', 0));
  render(<WorkspaceView />);

  fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));

  expect(await screen.findByText('Bright flat')).toBeInTheDocument();
});

it('lets an account from before start as an agent', async () => {
  signedIn('user');
  jest.mocked(becomeAgent).mockRejectedValueOnce(new ApiError('x', 500));
  render(<WorkspaceView />);
  const start = screen.getByRole('button', { name: 'Start as an agent' });
  fireEvent.click(start);
  expect(await screen.findByRole('alert')).toBeInTheDocument();
  expect(refreshUser).not.toHaveBeenCalled();

  jest.mocked(becomeAgent).mockResolvedValue({} as never);
  fireEvent.click(start);
  await waitFor(() => expect(refreshUser).toHaveBeenCalled());
  expect(listOwnProperties).not.toHaveBeenCalled();
});

it('lets a viewer of the agency read everything and change nothing', async () => {
  jest.mocked(getAgency).mockResolvedValue({ my_role: 'viewer' } as never);
  render(<WorkspaceView />);

  expect(await screen.findByText(/You are a viewer in your agency/)).toBeInTheDocument();
  expect(await screen.findByText('Bright flat')).toBeInTheDocument();
  expect(screen.getByRole('searchbox')).toBeInTheDocument();
  expect(screen.queryByRole('checkbox')).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /Edit|Import|Create|Add/ })).not.toBeInTheDocument();
});

it('offers a viewer without listings no import', async () => {
  jest.mocked(getAgency).mockResolvedValue({ my_role: 'viewer' } as never);
  jest.mocked(listOwnProperties).mockResolvedValue(nothing);
  render(<WorkspaceView />);

  expect(await screen.findByText('No listings yet')).toBeInTheDocument();
  await waitFor(() =>
    expect(screen.queryByRole('button', { name: /Import/ })).not.toBeInTheDocument()
  );
});
