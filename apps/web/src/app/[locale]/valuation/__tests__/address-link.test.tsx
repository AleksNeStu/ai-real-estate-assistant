import { redirect } from 'next/navigation';

import ValuationPage from '../page';

jest.mock('next-intl/server', () => ({ setRequestLocale: () => undefined }));
jest.mock('../valuation-view', () => ({ __esModule: true, default: () => null }));
jest.mock('@/components/valuation/official-prices', () => ({ OfficialPrices: () => null }));

const open = (searchParams: Record<string, string>) =>
  ValuationPage({
    params: Promise.resolve({ locale: 'pl' }),
    searchParams: Promise.resolve(searchParams),
  });

/**
 * The address form of the landing is a plain GET form, so it works before any
 * script has loaded. The page it opens turns the three fields into the link of
 * the answer: one address, one link.
 */
describe('an address that arrives from a form', () => {
  beforeEach(() => jest.clearAllMocks());

  it('goes to the page of its answer, and keeps where the visitor came from', async () => {
    await open({ city: 'Kraków', street: 'ul. Długa 5', area: '55', from: 'hero_price' });

    expect(redirect).toHaveBeenCalledWith('/pl/valuation/krakow~d_luga~55~x?from=hero_price');
  });

  it('stays on the form when no place was named', async () => {
    await open({ street: 'Długa', from: 'hero_price' });
    await open({});

    expect(redirect).not.toHaveBeenCalled();
  });
});
