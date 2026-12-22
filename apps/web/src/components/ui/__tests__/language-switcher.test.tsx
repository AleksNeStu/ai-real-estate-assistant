import { act, fireEvent, render, screen } from '@testing-library/react';

import { LanguageSwitcher } from '../language-switcher';
import { locales } from '@/i18n/config';
import { leaveFor } from '@/lib/leave';

jest.mock('@/lib/leave', () => ({ leaveFor: jest.fn() }));
const mockPathname = jest.fn();
jest.mock('@/i18n/navigation', () => ({ usePathname: () => mockPathname() }));

const mockLeave = leaveFor as jest.Mock;

/** Radix opens the menu on a pointer event jsdom does not have; the keyboard works. */
const open = () => fireEvent.keyDown(screen.getByTestId('language-switcher'), { key: 'Enter' });

async function choose(name: RegExp) {
  open();
  fireEvent.click(await screen.findByRole('menuitem', { name }));
}

describe('LanguageSwitcher', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    window.history.replaceState(null, '', '/en/search?q=flat%20in%20Krak%C3%B3w&min=2#map');
    mockPathname.mockReturnValue('/search');
  });

  it('loads the same page in the chosen language, with the search still in it', async () => {
    render(<LanguageSwitcher />);
    await choose(/Français/);

    expect(mockLeave).toHaveBeenCalledWith('/fr/search?q=flat%20in%20Krak%C3%B3w&min=2#map');
    expect(document.cookie).toContain('NEXT_LOCALE=fr');
  });

  it('shows that the page is on its way, and takes no second choice', async () => {
    render(<LanguageSwitcher />);
    await choose(/Polski/);

    expect(screen.getByTestId('language-switcher')).toBeDisabled();
    expect(screen.getByTestId('language-switcher')).toHaveAttribute('aria-busy', 'true');

    // "Back" brings the page out of the browser's cache as it was left.
    act(() => {
      fireEvent(window, new Event('pageshow'));
    });
    expect(screen.getByTestId('language-switcher')).toBeEnabled();
  });

  it('has no double slash on the home page', async () => {
    window.history.replaceState(null, '', '/en');
    mockPathname.mockReturnValue('/');
    render(<LanguageSwitcher />);
    await choose(/Русский/);

    expect(mockLeave).toHaveBeenCalledWith('/ru');
  });

  it('stays where it is when the language is the one on the screen', async () => {
    render(<LanguageSwitcher />);
    await choose(/English/);

    expect(mockLeave).not.toHaveBeenCalled();
  });

  it('offers every language of the interface', async () => {
    render(<LanguageSwitcher />);
    open();

    expect(await screen.findAllByRole('menuitem')).toHaveLength(locales.length);
  });
});
