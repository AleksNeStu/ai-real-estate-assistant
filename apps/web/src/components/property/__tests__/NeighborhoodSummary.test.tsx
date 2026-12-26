import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';

import { NeighborhoodSummary } from '../NeighborhoodSummary';
import { neighborhoodSummaryApi } from '@/lib/api';
import { hasPage } from '@/lib/distribution';

jest.mock('@/lib/api', () => ({
  neighborhoodSummaryApi: jest.fn(),
}));

jest.mock('@/lib/distribution', () => ({ hasPage: jest.fn() }));

const mockSummary = neighborhoodSummaryApi as jest.Mock;

/** The model is asked when the visitor asks for it. */
async function ask() {
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Ask AI about this area' }));
  });
}

describe('NeighborhoodSummary', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    jest.mocked(hasPage).mockReturnValue(true);
  });

  it('is not there in a distribution without the assistant', () => {
    jest.mocked(hasPage).mockReturnValue(false);
    const { container } = render(<NeighborhoodSummary city="Kraków" />);
    expect(hasPage).toHaveBeenCalledWith('/chat');
    expect(container).toBeEmptyDOMElement();
  });

  it('labels the summary as the model words, not a source', async () => {
    mockSummary.mockResolvedValue({ summary: 'A quiet district by the river.' });

    await act(async () => {
      render(<NeighborhoodSummary city="Kraków" neighborhood="Kazimierz" />);
    });
    await ask();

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
    await ask();

    await waitFor(() => expect(screen.getByText('No summary for this area.')).toBeInTheDocument());
    expect(screen.queryByTestId('neighborhood-summary-loading')).not.toBeInTheDocument();
  });

  it('says the summary is unavailable when the call fails', async () => {
    mockSummary.mockRejectedValue(new Error('down'));

    await act(async () => {
      render(<NeighborhoodSummary city="Kraków" />);
    });
    await ask();

    await waitFor(() =>
      expect(screen.getByText('Neighborhood summary unavailable right now.')).toBeInTheDocument()
    );
    // It can be asked again.
    expect(screen.getByRole('button', { name: 'Ask AI about this area' })).toBeInTheDocument();
    expect(screen.queryByTestId('neighborhood-summary-loading')).not.toBeInTheDocument();
  });

  it('spends no question of a visitor who only opened the listing', () => {
    render(<NeighborhoodSummary city="Kraków" neighborhood="Kazimierz" />);

    expect(mockSummary).not.toHaveBeenCalled();
  });

  it('drops an answer that belongs to the listing before', async () => {
    let answer: (value: { summary: string }) => void = () => {};
    mockSummary.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const { rerender } = render(<NeighborhoodSummary city="Kraków" neighborhood="Kazimierz" />);
    await ask();

    rerender(<NeighborhoodSummary city="Gdynia" neighborhood="Orłowo" />);
    await act(async () => answer({ summary: 'About Kazimierz.' }));

    expect(screen.queryByText('About Kazimierz.')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ask AI about this area' })).toBeInTheDocument();
  });

  it('renders nothing without a place', () => {
    const { container } = render(<NeighborhoodSummary />);

    expect(container).toBeEmptyDOMElement();
  });
});
