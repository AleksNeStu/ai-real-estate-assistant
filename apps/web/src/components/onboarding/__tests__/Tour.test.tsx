import { act, render, screen } from '@testing-library/react';

import { REPLAY_TOUR_EVENT } from '../replay-tour';
import { OnboardingTour } from '../Tour';
import { setConsent } from '@/lib/consent';

let mockPathname = '/search';
jest.mock('@/i18n/navigation', () => ({
  usePathname: () => mockPathname,
}));

function clearCookies() {
  for (const part of document.cookie.split(';')) {
    const name = part.split('=')[0]?.trim();
    if (name) document.cookie = `${name}=; Path=/; Max-Age=0`;
  }
}

describe('OnboardingTour and the cookie banner', () => {
  beforeEach(() => {
    jest.useFakeTimers();
    clearCookies();
    window.localStorage.clear();
    mockPathname = '/search';
  });
  afterEach(() => jest.useRealTimers());

  it('waits for the cookie answer, then shows', () => {
    render(<OnboardingTour />);
    act(() => {
      jest.advanceTimersByTime(3000);
    });
    expect(screen.queryByRole('button', { name: /skip/i })).not.toBeInTheDocument();

    act(() => {
      setConsent(false);
    });
    act(() => {
      jest.advanceTimersByTime(1600);
    });
    expect(screen.getByRole('button', { name: /skip/i })).toBeInTheDocument();
  });

  it('shows straight away for a visitor who answered before', () => {
    setConsent(true);
    render(<OnboardingTour />);
    act(() => {
      jest.advanceTimersByTime(1600);
    });
    expect(screen.getByRole('button', { name: /skip/i })).toBeInTheDocument();
  });

  it.each(['/', '/settings', '/leads'])('does not start by itself on %s', (path) => {
    mockPathname = path;
    setConsent(true);
    render(<OnboardingTour />);
    act(() => {
      jest.advanceTimersByTime(5000);
    });
    expect(screen.queryByRole('button', { name: /skip/i })).not.toBeInTheDocument();
  });

  it('goes away with the search page, and the footer link brings it back anywhere', () => {
    setConsent(true);
    const { rerender } = render(<OnboardingTour />);
    act(() => {
      jest.advanceTimersByTime(1600);
    });

    mockPathname = '/settings';
    rerender(<OnboardingTour />);
    expect(screen.queryByRole('button', { name: /skip/i })).not.toBeInTheDocument();

    act(() => {
      window.dispatchEvent(new Event(REPLAY_TOUR_EVENT));
    });
    expect(screen.getByRole('button', { name: /skip/i })).toBeInTheDocument();
  });
});
