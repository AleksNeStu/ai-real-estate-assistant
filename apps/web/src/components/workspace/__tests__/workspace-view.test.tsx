import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { useAuth } from '@/contexts/AuthContext';
import {
  ApiError,
  becomeAgent,
  createShortlist,
  getAgency,
  importOwnProperties,
  listOwnProperties,
  listShortlists,
  updateOwnProperty,
} from '@/lib/api';
import { checkA11y } from '@/lib/axe-helper';
import type { AgentProperty } from '@/lib/types';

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
  becomeAgent: jest.fn(),
  createShortlist: jest.fn(),
  getAgency: jest.fn(),
  importOwnProperties: jest.fn(),
  listOwnProperties: jest.fn(),
  listShortlists: jest.fn(),
  updateOwnProperty: jest.fn(),
}));

const refreshUser = jest.fn();
const signedIn = (role: string) =>
  jest.mocked(useAuth).mockReturnValue({ user: { role }, refreshUser } as never);

const flat: AgentProperty = {
  id: 'p1',
  reference: 'A-1',
  title: 'Bright flat',
  city: 'Kraków',
  address: 'Długa 5',
  listing_type: 'sale',
  price: 549_000,
  currency: 'PLN',
  area_sqm: 54.5,
  rooms: 3,
  floor: 0,
  has_balcony: true,
};
const house: AgentProperty = { id: 'p2', city: 'Łódź', listing_type: 'rent', price: 4_000 };

beforeEach(() => {
  jest.clearAllMocks();
  signedIn('agent');
  jest.mocked(getAgency).mockResolvedValue({ my_role: null } as never);
  jest.mocked(listOwnProperties).mockResolvedValue({ items: [flat, house], total: 2 });
  jest.mocked(listShortlists).mockResolvedValue({ items: [], total: 0 });
});

const file = new File(['miasto;cena\n'], 'oferty.csv', { type: 'text/csv' });

async function sendSheet() {
  fireEvent.change(screen.getByLabelText('File'), { target: { files: [file] } });
  fireEvent.submit(screen.getByLabelText('File').closest('form')!);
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
  jest.mocked(listOwnProperties).mockResolvedValue({ items: [], total: 0 });
  render(<WorkspaceView />);

  expect(await screen.findByText('No listings yet')).toBeInTheDocument();
  expect(screen.getAllByRole('button', { name: 'Import a spreadsheet' })).toHaveLength(1);
});

it('accounts for every row of the sheet', async () => {
  jest.mocked(importOwnProperties).mockResolvedValue({
    imported: 2,
    already_there: 1,
    errors: [{ row: 5, field: 'city', reason: 'missing' }],
    ignored_columns: ['Telefon'],
  });
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Import a spreadsheet' }));
  await sendSheet();

  const result = await screen.findByTestId('import-result');
  expect(importOwnProperties).toHaveBeenCalledWith(file, 'sale', 'PLN');
  expect(result).toHaveTextContent('2 listings added');
  expect(result).toHaveTextContent('1 was here before');
  expect(result).toHaveTextContent('Row 5: City — missing');
  expect(result).toHaveTextContent('Columns left out: Telefon');
  expect(listOwnProperties).toHaveBeenCalledTimes(2);

  fireEvent.click(within(result).getByRole('button', { name: 'Import another file' }));
  expect(screen.getByLabelText('File')).toBeInTheDocument();
});

it.each([
  [new ApiError('x', 422, undefined, undefined, { code: 'no_city_column' }), /No column with the city/],
  [new ApiError('x', 500), /could not answer this request/],
])('says why a sheet was refused', async (error, words) => {
  jest.mocked(importOwnProperties).mockRejectedValue(error);
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Import a spreadsheet' }));
  await sendSheet();

  expect(await screen.findByRole('alert')).toHaveTextContent(words);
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
  jest.mocked(listOwnProperties).mockResolvedValue({ items: [flat], total: 2 });
  render(<WorkspaceView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Show more (1 left)' }));
  await waitFor(() => expect(listOwnProperties).toHaveBeenLastCalledWith('', 1));

  jest.mocked(listOwnProperties).mockResolvedValue({ items: [], total: 0 });
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'Gdynia' } });
  fireEvent.submit(screen.getByRole('search'));
  expect(await screen.findByText('Nothing matches these words.')).toBeInTheDocument();
  expect(listOwnProperties).toHaveBeenLastCalledWith('Gdynia', 0);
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
  expect(screen.queryByRole('button', { name: /Edit|Import|Create/ })).not.toBeInTheDocument();
});

it('offers a viewer without listings no import', async () => {
  jest.mocked(getAgency).mockResolvedValue({ my_role: 'viewer' } as never);
  jest.mocked(listOwnProperties).mockResolvedValue({ items: [], total: 0 });
  render(<WorkspaceView />);

  expect(await screen.findByText('No listings yet')).toBeInTheDocument();
  await waitFor(() =>
    expect(screen.queryByRole('button', { name: /Import/ })).not.toBeInTheDocument()
  );
});
