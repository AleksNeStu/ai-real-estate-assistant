import { render, screen, waitFor } from '@testing-library/react';

import { DataCoverage } from '@/components/landing/data-coverage';

describe('DataCoverage', () => {
  it('says in a sentence that the catalogue did not answer', async () => {
    global.fetch = jest.fn(async () => ({
      ok: false,
      status: 503,
      json: async () => ({}),
    })) as unknown as typeof fetch;
    render(<DataCoverage />);

    await waitFor(() => expect(screen.getByText(/did not answer/)).toBeInTheDocument());
  });

  it('names the regions from the messages and does not give Poland the EU sub-line', async () => {
    global.fetch = jest.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({
        total: 3,
        agents: 1,
        cities: [{ name: 'Kraków', count: 3 }],
        currencies: ['PLN'],
      }),
    })) as unknown as typeof fetch;
    render(<DataCoverage />);

    await waitFor(() => expect(screen.getByText('Kraków')).toBeInTheDocument());
    const poland = screen.getByText('Poland').parentElement as HTMLElement;
    expect(poland).not.toHaveTextContent('DE · ES');
    expect(screen.getByText('European Union').parentElement).toHaveTextContent('DE · ES');
  });
});
