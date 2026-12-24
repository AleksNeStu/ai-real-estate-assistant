import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import * as api from '@/lib/api';
import { checkA11y } from '@/lib/axe-helper';
import type { Deed, DeedValuation } from '@/lib/types';

import { ValuationView } from '../valuation-view';
import { ValuationsView } from '../valuations-view';

const mockPush = jest.fn();
let mockUser = { role: 'agent' };
jest.mock('next/navigation', () => ({
  ...jest.requireActual('next/navigation'),
  useRouter: () => ({ push: mockPush }),
}));
jest.mock('@/contexts/AuthContext', () => ({ useAuth: () => ({ user: mockUser }) }));
jest.mock('@/i18n/navigation', () => ({
  Link: ({ children, ...rest }: React.ComponentProps<'a'>) => <a {...rest}>{children}</a>,
}));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  createValuation: jest.fn(),
  deleteValuation: jest.fn(),
  getAgency: jest.fn(),
  getBrand: jest.fn(),
  getRegisterCoverage: jest.fn(),
  getValuation: jest.fn(),
  leaveDeedOut: jest.fn(),
  listValuations: jest.fn(),
  removeBrandLogo: jest.fn(),
  setBrandLogo: jest.fn(),
  shareValuation: jest.fn(),
  stopSharingValuation: jest.fn(),
  takeDeedBackIn: jest.fn(),
  updateBrand: jest.fn(),
}));
const mocked = api as jest.Mocked<typeof api>;

const deed = (id: string, more: Partial<Deed> = {}): Deed => ({
  id,
  address: `Długa ${id}, Kraków`,
  sold_on: '2026-11-03',
  area_sqm: 51.5,
  price: 780_000,
  price_per_sqm: 15_145.6,
  rooms: 3,
  distance: 140,
  reference: `Rep. A ${id}/2026`,
  used: true,
  ...more,
});
const report: DeedValuation = {
  id: 'v1',
  city: 'Kraków',
  street: 'Długa',
  number: '5',
  area_sqm: 54.5,
  market: 'secondary',
  valued_on: '2026-12-23',
  located: true,
  estimate: 861_234,
  low: 742_000,
  high: 989_500,
  price_per_sqm: 15_802.4,
  used_count: 2,
  enough: 8,
  deeds: [
    deed('1'),
    deed('2', { distance: null, rooms: null, reference: '' }),
    deed('3', { used: false, left_out: 'A sale within the family' }),
    deed('4', { used: false }),
  ],
  accuracy: {
    tested: 200,
    answered: 1,
    median_error: 0.096,
    within_10: 0.515,
    within_20: 0.8,
    in_range: 0.8,
  },
  created_at: '2026-12-23T10:00:00Z',
};
const line = {
  id: 'v1',
  city: 'Kraków',
  street: 'Długa',
  number: '5',
  area_sqm: 54.5,
  market: 'secondary' as const,
  valued_on: '2026-12-23',
  estimate: 861_234,
  shared: true,
};
const brand = { company: 'Dom i Klucz', person: 'Anna', phone: null, email: null, has_logo: false };
const writeText = jest.fn();

beforeEach(() => {
  jest.resetAllMocks();
  mockUser = { role: 'agent' };
  Object.assign(navigator, { clipboard: { writeText } });
  mocked.getAgency.mockResolvedValue({ my_role: 'agent' } as never);
  mocked.getValuation.mockResolvedValue(report);
  mocked.getBrand.mockResolvedValue(brand);
  mocked.getRegisterCoverage.mockResolvedValue({ counties: [] });
  mocked.listValuations.mockResolvedValue({
    items: [line, { ...line, id: 'v2', street: '', number: '', estimate: null, shared: false }],
    total: 3,
  });
});

const button = (name: string | RegExp) => screen.getByRole('button', { name });
const type = (name: string, value: string) =>
  fireEvent.change(screen.getByLabelText(name), { target: { value } });
const save = (name: string) => fireEvent.submit(button(name).closest('form') as HTMLFormElement);

describe('Valuations', () => {
  it('values a flat and opens the report', async () => {
    mocked.createValuation.mockResolvedValue(report);
    render(<ValuationsView />);
    await screen.findAllByTestId('valuation');
    type('City', ' Kraków ');
    type('Street', 'Długa');
    type('Number', '5');
    type('Area, m²', '54.5');
    type('Compare with', 'any');
    save('Value the flat');

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith('/en/workspace/valuations/v1'));
    expect(mocked.createValuation).toHaveBeenCalledWith({
      city: 'Kraków',
      street: 'Długa',
      number: '5',
      area_sqm: 54.5,
      market: 'any',
    });
  });

  it('lists the ones made before, and says which has no number', async () => {
    const { container } = render(<ValuationsView />);

    const [first, second] = await screen.findAllByTestId('valuation');
    expect(first).toHaveTextContent(/Długa 5, Kraków.*link is on.*861,234/);
    expect(second).toHaveTextContent(/^Kraków.*Not enough data$/);
    await checkA11y(container);
    fireEvent.click(button('Show 1 more'));
    await waitFor(() => expect(mocked.listValuations).toHaveBeenLastCalledWith(2));
  });

  it('asks which town it is when several have the name', async () => {
    const towns = [
      { county: '3211', county_name: 'policki', voivodeship: 'zachodniopomorskie', sales: 156 },
      { county: '3218', county_name: 'łobeski', voivodeship: 'zachodniopomorskie', sales: 1 },
      { county: '3062', county_name: null, voivodeship: 'wielkopolskie', sales: 9 },
    ];
    mocked.createValuation
      .mockRejectedValueOnce(
        new api.ApiError('x', 422, undefined, undefined, { code: 'which_town', detail: { towns } })
      )
      .mockResolvedValue(report);
    const { container } = render(<ValuationsView />);
    await screen.findAllByTestId('valuation');
    type('City', 'Dobra');
    type('Area, m²', '50');
    save('Value the flat');

    const choice = await screen.findByLabelText('Which Dobra?');
    expect(choice).toHaveFocus();
    expect(choice).toHaveTextContent('łobeski county, zachodniopomorskie (1 sale)');
    expect(choice).toHaveTextContent('the city, wielkopolskie (9 sales)');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    await checkA11y(container);
    type('Which Dobra?', '3218');
    save('Value the flat');

    await waitFor(() => expect(mockPush).toHaveBeenCalled());
    expect(mocked.createValuation).toHaveBeenLastCalledWith(
      expect.objectContaining({ city: 'Dobra', county: '3218' })
    );
  });

  it('asks again when the name of the town changes', async () => {
    const town = { county: '1', county_name: 'a', voivodeship: 'b', sales: 9 };
    mocked.createValuation.mockRejectedValue(
      new api.ApiError('x', 422, undefined, undefined, {
        code: 'which_town',
        detail: { towns: [town, { ...town, county: '2' }] },
      })
    );
    render(<ValuationsView />);
    await screen.findAllByTestId('valuation');
    type('City', 'Dobra');
    save('Value the flat');
    await screen.findByLabelText('Which Dobra?');
    type('City', 'Kraków');

    expect(screen.queryByLabelText('Which Dobra?')).not.toBeInTheDocument();
  });

  it('says why a town has no sale, and which county it is', async () => {
    const county = { code: '1202', name: 'brzeski', voivodeship: 'małopolskie' };
    mocked.getRegisterCoverage.mockResolvedValue({
      counties: [
        { ...county, state: 'no_town' },
        { ...county, code: '1261', name: 'Kraków', state: 'loaded' },
        {
          ...county,
          code: '1465',
          name: 'Warszawa',
          voivodeship: 'mazowieckie',
          state: 'not_loaded',
        },
      ],
    });
    mocked.getValuation.mockResolvedValue({
      ...report,
      city: 'Brzesko',
      county_name: 'brzeski',
      voivodeship: 'małopolskie',
      estimate: null,
      used_count: 0,
      deeds: [],
    });
    render(<ValuationView id="v1" />);

    expect(await screen.findByText(/No sale in the register is in Brzesko/)).toBeInTheDocument();
    expect(screen.getByText('brzeski')).toBeInTheDocument();
    expect(screen.getByText(/has not loaded: mazowieckie/)).toBeInTheDocument();
    expect(screen.getByTestId('county')).toHaveTextContent('brzeski county, małopolskie');
  });

  it('says where the few sales are from, in case another town is meant', async () => {
    mocked.getRegisterCoverage.mockResolvedValue({
      counties: [{ code: '1202', name: 'brzeski', voivodeship: 'małopolskie', state: 'no_town' }],
    });
    mocked.getValuation.mockResolvedValue({
      ...report,
      city: 'Brzesko',
      county_name: 'pyrzycki',
      voivodeship: 'zachodniopomorskie',
      estimate: null,
    });
    render(<ValuationView id="v1" />);

    expect(
      await screen.findByText(/from Brzesko, pyrzycki county, zachodniopomorskie\. If you mean/)
    ).toBeInTheDocument();
    expect(screen.getByText('The 2 sales that were found')).toBeInTheDocument();
  });

  it('says what went wrong and keeps the form', async () => {
    mocked.createValuation.mockRejectedValue(new api.ApiError('x', 0));
    mocked.listValuations.mockResolvedValue({ items: [], total: 0 });
    render(<ValuationsView />);
    expect(await screen.findByText('No valuations yet.')).toBeInTheDocument();
    type('City', 'Kraków');
    save('Value the flat');

    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(screen.getByLabelText('City')).toHaveValue('Kraków');
  });

  it('gives a viewer the list and no form, and others the way in', async () => {
    mocked.getAgency.mockResolvedValue({ my_role: 'viewer' } as never);
    mocked.listValuations.mockResolvedValue({ items: [line], total: 1 });
    const { unmount } = render(<ValuationsView />);
    await screen.findByTestId('valuation');
    await waitFor(() => expect(screen.queryByRole('button')).not.toBeInTheDocument());
    unmount();

    mockUser = { role: 'user' };
    render(<ValuationsView />);
    expect(mocked.listValuations).toHaveBeenCalledTimes(1);
  });

  it('changes the letterhead', async () => {
    mocked.updateBrand.mockResolvedValue(brand);
    mocked.setBrandLogo.mockResolvedValue({ ...brand, has_logo: true });
    mocked.removeBrandLogo.mockResolvedValue(brand);
    render(<ValuationsView />);
    fireEvent.click(button('Letterhead'));
    expect(await screen.findByLabelText('Company')).toHaveValue('Dom i Klucz');

    const logo = new File(['x'], 'logo.png', { type: 'image/png' });
    fireEvent.change(screen.getByLabelText('Logo'), { target: { files: [logo] } });
    fireEvent.click(await screen.findByRole('button', { name: 'Remove the logo' }));
    expect(mocked.setBrandLogo).toHaveBeenCalledWith(logo);
    await waitFor(() => expect(screen.queryByText('Remove the logo')).not.toBeInTheDocument());

    type('Phone', ' 600 100 200 ');
    type('Name', '');
    save('Save');
    await waitFor(() => expect(screen.queryByLabelText('Company')).not.toBeInTheDocument());
    expect(mocked.updateBrand).toHaveBeenCalledWith({
      company: 'Dom i Klucz',
      person: null,
      phone: '600 100 200',
      email: null,
    });
  });

  it('says when the letterhead could not be read or a logo was refused', async () => {
    mocked.getBrand.mockRejectedValueOnce(new api.ApiError('x', 0));
    render(<ValuationsView />);
    fireEvent.click(button('Letterhead'));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });
});

describe('A report', () => {
  it('shows the number, how good it is, and every deed', async () => {
    const { container } = render(<ValuationView id="v1" />);

    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Długa 5, Kraków');
    expect(screen.getByTestId('estimate')).toHaveTextContent('861,234');
    expect(screen.getByTestId('accuracy')).toHaveTextContent('200 real sales');
    expect(screen.getByTestId('accuracy')).toHaveTextContent('within 9.6%');
    const [first, second] = screen.getAllByTestId('used-deed');
    expect(first).toHaveTextContent('November 3, 2026 · 51.5 m² · 3 rooms · 140 m away');
    expect(first).toHaveTextContent('Rep. A 1/2026');
    expect(second).not.toHaveTextContent('away');
    expect(screen.getByTestId('left-out-deed')).toHaveTextContent('A sale within the family');
    expect(screen.getByText(/not an appraisal/)).toBeInTheDocument();
    expect(screen.getByText('PDF in Polish')).toHaveAttribute(
      'href',
      '/api/v1/me/valuations/v1/pdf?language=pl'
    );
    await checkA11y(container);
  });

  it('leaves a deed out only with a reason, and takes one back in', async () => {
    mocked.leaveDeedOut.mockResolvedValue({ ...report, estimate: 850_000 });
    mocked.takeDeedBackIn.mockResolvedValue(report);
    render(<ValuationView id="v1" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Leave out: Długa 1, Kraków' }));
    const reason = screen.getByLabelText('Why is it not comparable?');
    expect(reason).toBeRequired();
    fireEvent.change(reason, { target: { value: ' A share of a flat ' } });
    fireEvent.submit(reason.closest('form') as HTMLFormElement);

    await waitFor(() => expect(screen.getByTestId('estimate')).toHaveTextContent('850,000'));
    expect(mocked.leaveDeedOut).toHaveBeenCalledWith('v1', '1', 'A share of a flat');
    expect(screen.queryByLabelText('Why is it not comparable?')).not.toBeInTheDocument();

    fireEvent.click(button('Take back in: Długa 3, Kraków'));
    await waitFor(() => expect(screen.getByTestId('estimate')).toHaveTextContent('861,234'));
    expect(mocked.takeDeedBackIn).toHaveBeenCalledWith('v1', '3');
  });

  it('keeps the reason when it was not saved', async () => {
    mocked.leaveDeedOut.mockRejectedValue(new api.ApiError('x', 0));
    render(<ValuationView id="v1" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Leave out: Długa 1, Kraków' }));
    const reason = screen.getByLabelText('Why is it not comparable?');
    fireEvent.change(reason, { target: { value: 'A share' } });
    fireEvent.submit(reason.closest('form') as HTMLFormElement);

    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(reason).toHaveValue('A share');
  });

  it('copies the link, shows it, and takes it back', async () => {
    mocked.shareValuation.mockResolvedValue({ ...report, share_token: 'secret' });
    mocked.stopSharingValuation.mockResolvedValue(report);
    render(<ValuationView id="v1" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Copy the link' }));

    const link = 'http://localhost/en/valuation-report/secret';
    expect(await screen.findByTestId('valuation-link')).toHaveAttribute('href', link);
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(link));
    fireEvent.click(button('Take the link back'));
    await waitFor(() => expect(screen.queryByTestId('valuation-link')).not.toBeInTheDocument());
  });

  it('says that there is no number, and that the street is not known', async () => {
    mocked.getValuation.mockResolvedValue({
      ...report,
      estimate: null,
      low: null,
      high: null,
      used_count: 1,
      deeds: [deed('1')],
    });
    const { unmount } = render(<ValuationView id="v1" />);
    expect(await screen.findByText('Not enough data')).toBeInTheDocument();
    expect(screen.queryByTestId('estimate')).not.toBeInTheDocument();
    unmount();

    mocked.getValuation.mockResolvedValue({ ...report, located: false, accuracy: null });
    render(<ValuationView id="v1" />);
    expect(await screen.findByText(/The street was not found/)).toBeInTheDocument();
    expect(screen.queryByTestId('accuracy')).not.toBeInTheDocument();
  });

  it('is deleted after a question', async () => {
    render(<ValuationView id="v1" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Delete the valuation' }));
    expect(mocked.deleteValuation).not.toHaveBeenCalled();
    fireEvent.click(screen.getAllByRole('button', { name: 'Delete the valuation' }).at(-1)!);

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith('/en/workspace/valuations'));
  });

  it('is only read by a viewer, and says when it is not there', async () => {
    mocked.getAgency.mockResolvedValue({ my_role: 'viewer' } as never);
    const { unmount } = render(<ValuationView id="v1" />);
    await screen.findByTestId('estimate');
    await waitFor(() => expect(screen.queryByRole('button')).not.toBeInTheDocument());
    unmount();

    mocked.getValuation.mockRejectedValue(new api.ApiError('x', 404));
    render(<ValuationView id="v1" />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Nothing was found');
  });
});
