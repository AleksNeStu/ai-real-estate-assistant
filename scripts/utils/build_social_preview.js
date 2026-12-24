/**
 * Builds the two link previews from the live demo.
 *
 *   node scripts/utils/build_social_preview.js [address]
 *
 * The card is laid out inside a page of the site, so it is set in the site's
 * own type and tokens, and the panel on it is a photograph of an answer. A
 * redesign is one command away from its cards.
 *
 * Writes .github/social-preview.png (1280x640, GitHub) and
 * apps/web/public/og-image.png (1200x630, the site).
 */
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const BASE = process.argv[2] || "https://demo.propvectorai.com";
const ROOT = path.join(__dirname, "..", "..");
const { product } = JSON.parse(
  fs.readFileSync(path.join(ROOT, "apps/web/src/lib/metrics/data.json"), "utf8")
);
const CARDS = [
  { file: ".github/social-preview.png", width: 1280, height: 640 },
  { file: "apps/web/public/og-image.png", width: 1200, height: 630 },
];
const ANSWER = "/en/valuation/krakow~d_luga~55~x";

async function photograph(context) {
  const page = await context.newPage();
  // Narrow enough for the panel to show whole rows, wide enough for a row to be one line.
  await page.setViewportSize({ width: 700, height: 800 });
  await page.addInitScript(() => localStorage.setItem("onboarding-tour-dismissed-v1", "1"));
  await page.goto(`${BASE}/en`, { waitUntil: "load" });
  await page
    .getByRole("button", { name: "Reject" })
    .click({ timeout: 8000 })
    .catch(() => {});
  await page.goto(`${BASE}${ANSWER}`, { waitUntil: "load" });
  // The price and the sales behind it, without the bars of the site.
  const price = page.getByTestId("register-valuation");
  await price.waitFor({ timeout: 60000 });
  await page.addStyleTag({ content: "header{display:none}" });
  const { x, y, width } = await price.boundingBox();
  const shot = await page.screenshot({
    fullPage: true,
    clip: { x: x - 20, y: y - 12, width: width + 40, height: 640 },
  });
  await page.close();
  return `data:image/png;base64,${shot.toString("base64")}`;
}

function card(photo) {
  const facts = [
    "MIT, self-hosted",
    `${product.providers} LLM providers`,
    `${product.languages} languages`,
    "FastAPI + Next.js",
  ];
  const chip =
    "border:1px solid hsl(var(--border));background:hsl(var(--card));border-radius:999px;padding:7px 15px";
  return `
  <div id="card" style="position:fixed;inset:0;z-index:2147483647;overflow:hidden;background:hsl(var(--background));color:hsl(var(--foreground));font-family:var(--font-geist-sans)">
    <div style="position:absolute;inset:0;background:radial-gradient(60% 90% at 78% 60%,hsl(var(--action)/.22),transparent 70%)"></div>
    <div style="position:absolute;inset:0;opacity:.05;background-image:linear-gradient(hsl(var(--foreground)) 1px,transparent 1px),linear-gradient(90deg,hsl(var(--foreground)) 1px,transparent 1px);background-size:48px 48px"></div>
    <img src="${photo}" style="position:absolute;right:32px;top:64px;width:560px;max-width:none;border-radius:14px;border:1px solid hsl(var(--border));box-shadow:0 30px 90px rgb(0 0 0/.6)">
    <div style="position:absolute;left:64px;top:60px;bottom:56px;width:500px;display:flex;flex-direction:column">
      <div id="brand" style="display:flex;align-items:center;gap:14px;font-size:27px;font-weight:600"></div>
      <div style="margin-top:auto;font-size:46px;line-height:1.08;font-weight:600;letter-spacing:-.035em">A price analysis the seller can work out again.</div>
      <div style="margin-top:22px;font-size:24px;line-height:1.38;color:hsl(var(--muted-foreground))">The registered sales most like the flat, each with its date, area and price.</div>
      <div style="margin-top:auto;display:flex;flex-wrap:wrap;gap:10px;font-size:18px">
        ${facts.map((fact) => `<span style="${chip}">${fact}</span>`).join("")}
      </div>
    </div>
  </div>`;
}

async function main() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    locale: "en-US",
    colorScheme: "dark",
  });
  const photo = await photograph(context);
  for (const { file, width, height } of CARDS) {
    const page = await context.newPage();
    await page.setViewportSize({ width, height });
    await page.goto(`${BASE}/en`, { waitUntil: "load" });
    await page.evaluate((html) => {
      const mark = document.querySelector("[data-bar-row] a").firstElementChild.cloneNode(true);
      mark.style.zoom = "1.6";
      // The page behind the card keeps no scrollbar, or the card ends before it.
      document.documentElement.style.overflow = "hidden";
      document.documentElement.style.scrollbarGutter = "auto";
      document.body.insertAdjacentHTML("beforeend", html);
      document.getElementById("brand").append(mark, "PropVector AI");
    }, card(photo));
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(ROOT, file) });
    console.log(file, `${Math.round(fs.statSync(path.join(ROOT, file)).size / 1024)} kB`);
    await page.close();
  }
  await browser.close();
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
