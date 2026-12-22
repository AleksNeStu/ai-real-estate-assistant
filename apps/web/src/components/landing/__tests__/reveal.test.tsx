import { act, render, screen } from '@testing-library/react';

import { RevealObserver } from '../reveal-observer';
import { Section } from '../section';

type Callback = (entries: Array<{ isIntersecting: boolean; target: Element }>) => void;

describe('Section', () => {
  it('frames a landing section on the page measure and the shared gutter', () => {
    render(
      <Section id="faq">
        <h2>FAQ</h2>
      </Section>
    );

    // The ground runs edge to edge; the column inside it keeps the measure.
    const column = screen.getByRole('heading', { name: 'FAQ' }).parentElement!;
    expect(column).toHaveClass('max-w-page', 'px-6', 'py-20');
    expect(column).not.toHaveAttribute('data-reveal');
    const section = column.parentElement!;
    expect(section.tagName).toBe('SECTION');
    expect(section).toHaveAttribute('id', 'faq');
    expect(section).toHaveClass('scroll-mt-16');
  });

  it('marks a section for the reveal only when asked', () => {
    render(
      <Section reveal>
        <p>body</p>
      </Section>
    );

    expect(screen.getByText('body').parentElement).toHaveAttribute('data-reveal', '');
  });
});

describe('RevealObserver', () => {
  const original = globalThis.IntersectionObserver;

  afterEach(() => {
    globalThis.IntersectionObserver = original;
  });

  it('shows each block once, as it scrolls into view, and then forgets it', () => {
    let callback: Callback = () => {};
    const observe = jest.fn();
    const unobserve = jest.fn();
    const disconnect = jest.fn();
    globalThis.IntersectionObserver = jest.fn((cb: Callback) => {
      callback = cb;
      return { observe, unobserve, disconnect };
    }) as unknown as typeof IntersectionObserver;

    const { unmount } = render(
      <>
        <Section reveal>
          <p>first</p>
          <p>second</p>
        </Section>
        <RevealObserver />
      </>
    );

    const first = screen.getByText('first');
    const second = screen.getByText('second');
    expect(observe).toHaveBeenCalledTimes(2);

    act(() => {
      callback([
        { isIntersecting: true, target: first },
        { isIntersecting: false, target: second },
      ]);
    });

    expect(first).toHaveClass('is-in');
    expect(second).not.toHaveClass('is-in');
    expect(unobserve).toHaveBeenCalledWith(first);

    unmount();
    expect(disconnect).toHaveBeenCalled();
  });

  it('shows every block at once where the browser cannot observe', () => {
    // @ts-expect-error - a browser without the API
    delete globalThis.IntersectionObserver;

    render(
      <>
        <Section reveal>
          <p>only</p>
        </Section>
        <RevealObserver />
      </>
    );

    expect(screen.getByText('only')).toHaveClass('is-in');
  });
});
