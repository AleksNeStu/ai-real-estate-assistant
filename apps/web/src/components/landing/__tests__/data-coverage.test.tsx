import { render, screen, waitFor } from '@testing-library/react';

import { DataCoverage } from '@/components/landing/data-coverage';

describe('DataCoverage', () => {
  it('says in a sentence that the catalogue did not answer', async () => {
    global.fetch = jest.fn(async () => ({
      ok: false,
      status: 503,
      json: async () => ({}),
    })) as unknown as typeof fetch;
    render(<DataCoverage counties={380} silent={141} />);

    await waitFor(() => expect(screen.getByText(/did not answer/)).toBeInTheDocument());
  });

  it('says how much of the country the register can answer for', () => {
    render(<DataCoverage initialStats={null} counties={380} silent={141} />);

    const row = (text: RegExp) => screen.getByText(text).closest('div') as HTMLElement;
    expect(row(/publish their sales without the town/)).toHaveTextContent('141');
    expect(row(/name the town/)).toHaveTextContent('239');
  });

  it('promises no feed for a country that has none', () => {
    render(<DataCoverage initialStats={null} counties={380} silent={141} />);

    expect(screen.queryByText('planned')).toBeNull();
    expect(screen.queryByText('Live provider')).toBeNull();
  });
});
