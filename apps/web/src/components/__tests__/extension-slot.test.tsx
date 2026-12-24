import { render, screen, waitFor } from '@testing-library/react';

import { ClientView } from '@/components/workspace/client-view';
import { ListingDialog } from '@/components/workspace/listing-dialog';
import { ValuationReport } from '@/components/workspace/valuation-report';
import { ValuationView } from '@/components/workspace/valuation-view';
import { slots } from '@/extensions/slots';
import { getAgency, getClient, getValuation } from '@/lib/api';
import type { AgentProperty, Client, DeedValuation } from '@/lib/types';

import { ExtensionSlot } from '../extension-slot';

/** A distribution puts a block of its own on a page, and the page stays whole without it. */

jest.mock('@/extensions/slots', () => ({ slots: {} }));
jest.mock('next/navigation', () => ({
  ...jest.requireActual('next/navigation'),
  useRouter: () => ({ push: jest.fn() }),
}));
jest.mock('@/contexts/AuthContext', () => ({ useAuth: () => ({ user: { role: 'agent' } }) }));
jest.mock('@/hooks/useCapabilities', () => ({ useCapabilities: () => ({ capabilities: null }) }));
jest.mock('@/i18n/navigation', () => ({
  Link: ({ children, ...rest }: React.ComponentProps<'a'>) => <a {...rest}>{children}</a>,
}));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  getAgency: jest.fn(),
  getClient: jest.fn(),
  getClientMatches: jest.fn(() => new Promise(() => {})),
  getValuation: jest.fn(),
}));

const client: Client = {
  id: 'c1',
  name: 'Jan Nowak',
  email: 'jan@example.com',
  phone: null,
  status: 'open',
  next_step: null,
  next_on: null,
  wants: null,
  shortlists: [],
  notes: [{ id: 'n1', kind: 'note', text: 'Has a dog', created_at: '2026-12-20T10:00:00Z' }],
  enquiries: [],
  viewings: [],
};
const listing: AgentProperty = { id: 'p1', city: 'Kraków', photos: [] };
const valuation: DeedValuation = {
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
  used_count: 0,
  enough: 8,
  deeds: [],
  accuracy: null,
  created_at: '2026-12-23T10:00:00Z',
};

beforeEach(() => {
  jest.mocked(getAgency).mockResolvedValue({ my_role: 'agent' } as never);
  jest.mocked(getClient).mockResolvedValue(client);
  jest.mocked(getValuation).mockResolvedValue(valuation);
});
afterEach(() => {
  for (const name of Object.keys(slots)) delete slots[name as keyof typeof slots];
  jest.restoreAllMocks();
});

/** The text of `first` stands before the text of `second` on the page. */
const inOrder = (first: HTMLElement, second: HTMLElement) =>
  expect(first.compareDocumentPosition(second)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);

describe('A slot', () => {
  it('leaves nothing on the page when it is empty', () => {
    const { container } = render(<ExtensionSlot name="client" client={client} looksOn={false} />);

    expect(container).toBeEmptyDOMElement();
  });

  it('adds the block and no element around it', () => {
    slots.client = ({ client: who, looksOn }) => <p>{`${who.name} ${looksOn}`}</p>;

    const { container } = render(<ExtensionSlot name="client" client={client} looksOn />);

    expect(container.innerHTML).toBe('<p>Jan Nowak true</p>');
  });

  it('drops a block that fails and says so in the console', () => {
    const logged = jest.spyOn(console, 'error').mockImplementation(() => {});
    slots.client = () => {
      throw new Error('broken block');
    };

    const { container } = render(
      <main>
        <h1>The page</h1>
        <ExtensionSlot name="client" client={client} looksOn={false} />
      </main>
    );

    expect(container.innerHTML).toBe('<main><h1>The page</h1></main>');
    expect(logged.mock.calls.flat()).toContainEqual(new Error('broken block'));
  });
});

describe('The card of a client', () => {
  it('has the block after the notes', async () => {
    slots.client = ({ client: who, looksOn }) => (
      <p>{`Added for ${who.id}, looks on: ${looksOn}`}</p>
    );
    render(<ClientView id="c1" />);

    inOrder(
      await screen.findByText('Has a dog'),
      screen.getByText('Added for c1, looks on: false')
    );
    inOrder(
      screen.getByText(/^Added for/),
      screen.getByRole('button', { name: 'Delete the client' })
    );
  });

  it('tells the block about somebody who only looks on', async () => {
    jest.mocked(getAgency).mockResolvedValue({ my_role: 'viewer' } as never);
    slots.client = ({ looksOn }) => <p>{`Looks on: ${looksOn}`}</p>;
    render(<ClientView id="c1" />);

    await waitFor(() => expect(screen.getByText('Looks on: true')).toBeInTheDocument());
  });
});

describe('The dialog of a listing', () => {
  const dialog = (saved?: AgentProperty) => (
    <ListingDialog listing={saved} onClose={jest.fn()} onSaved={jest.fn()} onDeleted={jest.fn()} />
  );

  it('has the block under the photos', () => {
    slots.listing = ({ listing: which }) => <p>{`Added for ${which.id}`}</p>;
    render(dialog(listing));

    inOrder(screen.getByLabelText('Add photos'), screen.getByText('Added for p1'));
    inOrder(
      screen.getByText('Added for p1'),
      screen.getByRole('button', { name: 'Delete the listing' })
    );
    // A button of the block must not send the form of the listing.
    expect(screen.getByText('Added for p1').closest('form')).toBeNull();
  });

  it('has none before the listing is saved', () => {
    slots.listing = () => <p>Added</p>;
    render(dialog());

    expect(screen.queryByText('Added')).not.toBeInTheDocument();
  });
});

describe('A valuation', () => {
  beforeEach(() => {
    slots.valuation = ({ valuation: which, looksOn }) => (
      <p>{`Added for ${which.id}, looks on: ${looksOn}`}</p>
    );
  });

  it('has the block under the report', async () => {
    render(<ValuationView id="v1" />);

    const block = await screen.findByText('Added for v1, looks on: false');
    inOrder(screen.getAllByText(/861/)[0], block);
    inOrder(block, screen.getByRole('button', { name: 'Delete the valuation' }));
  });

  it('has none in the report a seller opens from a link', () => {
    render(<ValuationReport figures={valuation} />);

    expect(screen.queryByText(/^Added for/)).not.toBeInTheDocument();
  });
});
