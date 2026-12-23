import AxeBuilder from '@axe-core/playwright';
import { expect, type Page } from '@playwright/test';

/** The two phones every screen of the workspace has to fit. */
const PHONES = [320, 390];
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

/** The page fits both phones, every control on it can be reached, and axe agrees. */
export async function looksRight(page: Page, screen: string): Promise<void> {
  const before = page.viewportSize();
  for (const width of PHONES) {
    await page.setViewportSize({ width, height: 844 });
    // The bar measures itself after a resize and sheds what does not fit.
    await page.evaluate(
      () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))
    );
    // The body hides what sticks out, so a wide page is not enough of a sign:
    // the controls themselves are asked where they are.
    const outside = await page.evaluate(() => {
      const scope =
        document.querySelector('dialog[open]') ??
        document.querySelector('[role="menu"]') ??
        document.querySelector('#main-content');
      return [...(scope?.querySelectorAll('a, button, input, select, textarea, h1, h2, li') ?? [])]
        .map((element) => ({ element, box: element.getBoundingClientRect() }))
        .filter(({ box }) => box.width > 1 && (box.left < -0.5 || box.right > innerWidth + 0.5))
        .map(({ element, box }) => `${element.tagName} ${element.textContent?.slice(0, 40)} ${box.right}`);
    });
    expect(outside, `${screen} at ${width}px`).toEqual([]);
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(wide, `${screen} scrolls sideways at ${width}px`).toBeLessThanOrEqual(0);
  }
  const axe = new AxeBuilder({ page }).withTags(TAGS);
  // An open menu lies over the page, and what is left to see of a button under it is not
  // there to be pressed. The page is looked at on its own.
  if (await page.locator('[role="menu"]').count()) axe.include('[role="menu"]');
  const { violations } = await axe.analyze();
  expect(violations.map(({ id, nodes }) => `${id}: ${nodes[0].html}`), screen).toEqual([]);
  if (before) await page.setViewportSize(before);
}
