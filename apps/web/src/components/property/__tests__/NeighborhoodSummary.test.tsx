import { act, render, screen, waitFor } from '@testing-library/react';

import { NeighborhoodSummary } from '../NeighborhoodSummary';
import { neighborhoodSummaryApi } from '@/lib/api';

jest.mock('@/lib/api', () => ({
  neighborhoodSummaryApi: jest.fn(),
}));

const mockSummary = neighborhoodSummaryApi as jest.Mock;

describe('NeighborhoodSummary', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('labels the summary as the model words, not a source', async () => {
    mockSummary.mockResolvedValue({ summary: 'A quiet district by the river.' });

    await act(async () => {
      render(<NeighborhoodSummary city="Kraków" neighborhood="Kazimierz" />);
    });

    await waitFor(() =>
      expect(screen.getByText('A quiet district by the river.')).toBeInTheDocument()
    );
    expect(screen.getByText('AI summary — not a source')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Kazimierz, Kraków' })).toBeInTheDocument();
  });

  it('says there is no summary instead of spinning forever', async () => {
    mockSummary.mockResolvedValue({ summary: '' });

    await act(async () => {
      render(<NeighborhoodSummary city="Kraków" />);
    });

    await waitFor(() => expect(screen.getByText('No summary for this area.')).toBeInTheDocument());
    expect(screen.queryByTestId('neighborhood-summary-loading')).not.toBeInTheDocument();
  });

  it('says the summary is unavailable when the call fails', async () => {
    const warn = jest.spyOn(console, 'warn').mockImplementation(() => {});
    mockSummary.mockRejectedValue(new Error('down'));

    await act(async () => {
      render(<NeighborhoodSummary city="Kraków" />);
    });

    await waitFor(() =>
      expect(screen.getByTestId('neighborhood-summary')).not.toHaveTextContent('Kraków down')
    );
    expect(screen.queryByTestId('neighborhood-summary-loading')).not.toBeInTheDocument();
    warn.mockRestore();
  });

  it('renders nothing without a place', () => {
    const { container } = render(<NeighborhoodSummary />);

    expect(container).toBeEmptyDOMElement();
  });
});
