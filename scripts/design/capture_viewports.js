/**
 * Capture a set of pages at the review widths, in both themes, with the
 * numbers a design review reads off each one.
 *
 *   node scripts/design/capture_viewports.js <outDir> <themes> <url>[|name] ...
 *
 *   themes   dark,light  - the app's own theme switch (localStorage `theme`)
 *            none        - leave the page as it is (a third-party page)
 *   WIDTHS   env, default 375,768,1280
 *   FULL     env, 0 = the first viewport only
 *
 * Next to the PNGs it writes `report.json`: the horizontal overflow, the
 * headings, the media on the page, the tab lists and the controls visible in
 * the first viewport - the "before" and "after" metrics of a design round.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const [, , outDir, themesArg = 'dark,light', ...targets] = process.argv;
if (!outDir || targets.length === 0) {
  console.error('usage: capture_viewports.js <outDir> <dark,light|none> <url>[|name] ...');
  process.exit(2);
}
const themes = themesArg === 'none' ? ['as-is'] : themesArg.split(',');
const widths = (process.env.WIDTHS || '375,768,1280').split(',').map(Number);
const fullPage = process.env.FULL !== '0';
fs.mkdirSync(outDir, { recursive: true });

async function capture(browser, url, name, theme, width) {
  const context = await browser.newContext({
    viewport: { width, height: 900 },
    colorScheme: theme === 'light' ? 'light' : 'dark',
    deviceScaleFactor: 1,
  });
  if (theme !== 'as-is') {
    await context.addInitScript((value) => {
      try {
        localStorage.setItem('theme', value);
      } catch {
        // storage blocked: the colour-scheme emulation still applies
      }
    }, theme);
  }
  const page = await context.newPage();
  const started = Date.now();
  await page.goto(url, { waitUntil: 'networkidle', timeout: 60000 }).catch(() =>
    page.goto(url, { waitUntil: 'load', timeout: 60000 }).catch(() => {})
  );
  await page.waitForTimeout(2500);
  const metrics = await page.evaluate(() => {
    const visible = (el) => {
      const r = el.getBoundingClientRect();
      return r.top < window.innerHeight && r.bottom > 0 && r.width > 0 && r.height > 0;
    };
    return {
      overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      height: document.documentElement.scrollHeight,
      h1: [...document.querySelectorAll('h1')].map((h) => h.innerText.trim()).slice(0, 2),
      h2: [...document.querySelectorAll('h2')].map((h) => h.innerText.trim().slice(0, 90)),
      videos: document.querySelectorAll('video').length,
      iframes: document.querySelectorAll('iframe').length,
      tablists: document.querySelectorAll('[role=tablist]').length,
      firstViewportControls: [...document.querySelectorAll('a,button')]
        .filter(visible)
        .map((el) => el.innerText.trim().replace(/\s+/g, ' ').slice(0, 40))
        .filter(Boolean)
        .slice(0, 40),
    };
  });
  const file = path.join(outDir, `${name}-${theme}-${width}.png`);
  await page.screenshot({ path: file, fullPage });
  await context.close();
  return { name, url, theme, width, ms: Date.now() - started, ...metrics };
}

(async () => {
  const browser = await chromium.launch();
  const report = [];
  for (const target of targets) {
    const [url, name = 'page'] = target.split('|');
    for (const theme of themes) {
      for (const width of widths) {
        report.push(await capture(browser, url, name, theme, width));
      }
    }
  }
  await browser.close();
  fs.writeFileSync(path.join(outDir, 'report.json'), JSON.stringify(report, null, 2));
  console.log(`captured ${report.length} into ${outDir}`);
})();
