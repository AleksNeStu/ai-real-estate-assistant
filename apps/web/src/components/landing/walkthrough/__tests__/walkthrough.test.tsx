import { act, fireEvent, render, screen, within } from '@testing-library/react';

import { Walkthrough, STEP_COUNT } from '@/components/landing/walkthrough/walkthrough';
import {
  DEMO_COUNT,
  DEMO_PARSED,
  DEMO_QUESTION,
  DEMO_REGISTER,
  DEMO_RESULTS,
  SNAPSHOT_TAKEN,
} from '@/components/landing/walkthrough/fixture';
import { formatPrice, priceCurrency } from '@/lib/format';
import en from '../../../../../messages/en.json';

/**
 * The walkthrough of the first screen.
 *
 * Two things are held here. The control is a real WAI-ARIA tab list that a
 * keyboard can drive and a reader can stop. And every fact the panels show
 * comes from the module that publishes it - the snapshot in `fixture.ts`,
 * rendered through the product's own formatters - so the picture of the
 * product cannot state a number the product does not.
 */

// The heart button of a listing row links through the locale-aware router,
// which is an ES module the test runner does not load; the panels are inert
// pictures, so a plain anchor stands in for it.
jest.mock('@/i18n/navigation', () => ({
  Link: ({ children, href, ...rest }: { children: React.ReactNode; href: string }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
  usePathname: () => '/en',
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
}));

const copy = en.landing.walkthrough;

function mockReducedMotion(reduced: boolean) {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    configurable: true,
    value: jest.fn().mockImplementation((query: string) => ({
      matches: reduced && query.includes('reduce'),
      media: query,
      addEventListener: jest.fn(),
      removeEventListener: jest.fn(),
    })),
  });
}

function activePanel(): HTMLElement {
  const panels = screen.getAllByRole('tabpanel', { hidden: true });
  const visible = panels.filter((panel) => !panel.hasAttribute('hidden'));
  expect(visible).toHaveLength(1);
  return visible[0];
}

/** Intl writes a no-break space inside a price; compare text with any space as one. */
function norm(text: string | null | undefined): string {
  return (text ?? '').replace(/\s+/g, ' ').trim();
}

function progress(): HTMLElement {
  return screen.getByTestId('walkthrough-progress');
}

beforeEach(() => {
  mockReducedMotion(false);
  global.fetch = jest.fn() as unknown as typeof fetch;
});

describe('the walkthrough as a tab list', () => {
  it('has five numbered steps, the first one selected', () => {
    render(<Walkthrough locale="en" />);
    const tabs = screen.getAllByRole('tab');
    expect(tabs).toHaveLength(STEP_COUNT);
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true');
    expect(tabs[0]).toHaveAttribute('tabindex', '0');
    expect(tabs[1]).toHaveAttribute('tabindex', '-1');
    tabs.forEach((tab, index) => {
      expect(tab).toHaveTextContent(String(index + 1).padStart(2, '0'));
      expect(tab).toHaveAttribute('aria-controls', screen.getAllByRole('tabpanel', { hidden: true })[index].id);
    });
  });

  it('moves with the arrow keys, Home and End, and takes the focus along', () => {
    render(<Walkthrough locale="en" />);
    const tabs = screen.getAllByRole('tab');
    tabs[0].focus();
    fireEvent.keyDown(tabs[0], { key: 'ArrowRight' });
    expect(tabs[1]).toHaveAttribute('aria-selected', 'true');
    expect(tabs[1]).toHaveFocus();
    fireEvent.keyDown(tabs[1], { key: 'End' });
    expect(tabs[4]).toHaveAttribute('aria-selected', 'true');
    fireEvent.keyDown(tabs[4], { key: 'ArrowRight' });
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true');
    fireEvent.keyDown(tabs[0], { key: 'ArrowLeft' });
    expect(tabs[4]).toHaveAttribute('aria-selected', 'true');
    fireEvent.keyDown(tabs[4], { key: 'Home' });
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true');
  });

  it('writes one caption per step as text', () => {
    render(<Walkthrough locale="en" />);
    expect(screen.getByTestId('walkthrough-caption')).toHaveTextContent(copy.steps['1'].caption);
    fireEvent.click(screen.getAllByRole('tab')[3]);
    expect(screen.getByTestId('walkthrough-caption')).toHaveTextContent(copy.steps['4'].caption);
  });

  it('never calls the network: the panels are drawn from the snapshot', () => {
    render(<Walkthrough locale="en" />);
    screen.getAllByRole('tab').forEach((tab) => fireEvent.click(tab));
    expect(global.fetch).not.toHaveBeenCalled();
  });
});

describe('the walkthrough moves on its own, and stops for a reader', () => {
  it('advances when the bar under the step is full', () => {
    render(<Walkthrough locale="en" />);
    act(() => {
      fireEvent.animationEnd(progress());
    });
    expect(screen.getAllByRole('tab')[1]).toHaveAttribute('aria-selected', 'true');
  });

  it('holds still behind the visible pause button', () => {
    render(<Walkthrough locale="en" />);
    fireEvent.click(screen.getByRole('button', { name: copy.pause }));
    expect(progress()).toHaveAttribute('data-running', 'false');
    fireEvent.animationEnd(progress());
    expect(screen.getAllByRole('tab')[0]).toHaveAttribute('aria-selected', 'true');
    fireEvent.click(screen.getByRole('button', { name: copy.play }));
    expect(progress()).toHaveAttribute('data-running', 'true');
  });

  it('holds still while the pointer is over it or the focus is inside it', () => {
    render(<Walkthrough locale="en" />);
    const region = screen.getByTestId('walkthrough');
    fireEvent.mouseEnter(region);
    expect(progress()).toHaveAttribute('data-running', 'false');
    fireEvent.mouseLeave(region);
    expect(progress()).toHaveAttribute('data-running', 'true');
    fireEvent.focus(screen.getAllByRole('tab')[0]);
    expect(progress()).toHaveAttribute('data-running', 'false');
  });

  it('never advances on its own under reduced motion', () => {
    mockReducedMotion(true);
    render(<Walkthrough locale="en" />);
    expect(progress()).toHaveAttribute('data-running', 'false');
    fireEvent.animationEnd(progress());
    expect(screen.getAllByRole('tab')[0]).toHaveAttribute('aria-selected', 'true');
  });
});

describe('every fact on screen comes from the module that publishes it', () => {
  it('step 1: the question and the filters the search read out of it (fixture + lib/format)', () => {
    render(<Walkthrough locale="en" />);
    const panel = activePanel();
    expect(within(panel).getByTestId('wt-question')).toHaveTextContent(DEMO_QUESTION);
    const chips = within(panel).getAllByTestId('wt-chip').map((chip) => chip.textContent);
    expect(chips.join(' ')).toContain(DEMO_PARSED.city as string);
    expect(chips.join(' ')).toContain(formatPrice(DEMO_PARSED.max_price as number, 'PLN', 'en'));
  });

  it('step 2: every listing price is the formatter output of the snapshot row', () => {
    render(<Walkthrough locale="en" />);
    fireEvent.click(screen.getAllByRole('tab')[1]);
    const panel = activePanel();
    for (const { property } of DEMO_RESULTS) {
      const price = formatPrice(property.price, priceCurrency(property.currency), 'en');
      expect(norm(panel.textContent)).toContain(norm(price));
    }
  });

  it('step 3: the listing shows the first snapshot row', () => {
    render(<Walkthrough locale="en" />);
    fireEvent.click(screen.getAllByRole('tab')[2]);
    const panel = activePanel();
    const first = DEMO_RESULTS[0].property;
    expect(norm(panel.textContent)).toContain(
      norm(formatPrice(first.price, priceCurrency(first.currency), 'en'))
    );
  });

  it('step 2: the map draws the answers with a position, at their price, and says how many that is', () => {
    render(<Walkthrough locale="en" />);
    fireEvent.click(screen.getAllByRole('tab')[1]);
    const panel = activePanel();
    const pins = within(panel)
      .getAllByTestId('wt-pin')
      .map((pin) => norm(pin.textContent));
    expect(pins).toEqual(
      DEMO_RESULTS.map(({ property }) => norm(formatPrice(property.price as number, 'PLN', 'en')))
    );
    expect(panel).toHaveTextContent(`${DEMO_COUNT} matches · the first ${DEMO_RESULTS.length} on the map`);
  });

  it('step 4: the register median, sample and period are the snapshot of the register', () => {
    render(<Walkthrough locale="en" />);
    fireEvent.click(screen.getAllByRole('tab')[3]);
    const panel = activePanel();
    const median = formatPrice(DEMO_REGISTER.median_price_per_sqm as number, 'PLN', 'en');
    expect(norm(panel.textContent)).toContain(norm(`${median}/m²`));
    expect(panel).toHaveTextContent(`${DEMO_REGISTER.period_start} → ${DEMO_REGISTER.period_end}`);
    const sample = new Intl.NumberFormat('en').format(DEMO_REGISTER.sample_size);
    expect(panel).toHaveTextContent(sample);
  });

  it('step 5: what an account gives is the gate copy, not a second promise', () => {
    render(<Walkthrough locale="en" />);
    fireEvent.click(screen.getAllByRole('tab')[4]);
    const items = within(activePanel()).getAllByTestId('wt-save-item').map((li) => li.textContent);
    expect(items).toEqual([
      ...en.gate.routes.favorites.items.slice(0, 2),
      ...en.gate.routes['saved-searches'].items.slice(0, 2),
    ]);
  });

  it('dates the snapshot in the note under the frame', () => {
    render(<Walkthrough locale="en" />);
    expect(screen.getByText(SNAPSHOT_TAKEN, { exact: false })).toBeInTheDocument();
  });
});
