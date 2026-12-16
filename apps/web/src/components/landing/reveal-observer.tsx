'use client';

import { useEffect } from 'react';

/**
 * Brings the blocks of the `data-reveal` sections in as they scroll into
 * view (DESIGN.md §6). Each block is shown once and then forgotten, so
 * scrolling back up never hides anything again.
 *
 * The hidden state is CSS that only applies under the `js-reveal` class and
 * when motion is allowed; a browser without IntersectionObserver gets every
 * block at once.
 */
export function RevealObserver() {
  useEffect(() => {
    const blocks = Array.from(document.querySelectorAll<HTMLElement>('[data-reveal] > *'));
    if (typeof IntersectionObserver === 'undefined') {
      blocks.forEach((block) => block.classList.add('is-in'));
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-in');
            observer.unobserve(entry.target);
          }
        }
      },
      { rootMargin: '0px 0px -10% 0px' }
    );
    blocks.forEach((block) => observer.observe(block));
    return () => observer.disconnect();
  }, []);

  return null;
}
