import { act, fireEvent, render, screen } from '@testing-library/react';

import { ListingGenerator } from '../listing-generator';
import { generateListing } from '@/lib/api';

jest.mock('@/lib/api', () => ({
  generateListing: jest.fn(),
}));

let mockLocale = 'pl';
jest.mock('next-intl', () => {
  const actual = jest.requireActual('next-intl');
  return { ...actual, useLocale: () => mockLocale };
});

const mockGenerate = generateListing as jest.Mock;

async function generate() {
  render(<ListingGenerator propertyId="listing-1" />);
  await act(async () => {
    fireEvent.click(screen.getAllByRole('button')[0]);
  });
}

describe('ListingGenerator', () => {
  beforeEach(() => {
    mockGenerate.mockReset();
    mockGenerate.mockResolvedValue({ error: 'stop here' });
  });

  it('writes the listing in the language of the page', async () => {
    mockLocale = 'pl';
    await generate();

    expect(mockGenerate).toHaveBeenCalledWith(expect.objectContaining({ language: 'pl' }));
  });

  it('falls back to English for a page language the generator does not write', async () => {
    mockLocale = 'uk';
    await generate();

    expect(mockGenerate).toHaveBeenCalledWith(expect.objectContaining({ language: 'en' }));
  });

  it('says a failure in words, not the raw error', async () => {
    mockLocale = 'en';
    mockGenerate.mockRejectedValue(new Error('<html>502</html>'));
    await generate();

    expect(screen.queryByText(/<html>/)).not.toBeInTheDocument();
  });
});
