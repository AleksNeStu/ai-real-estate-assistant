/**
 * Films the live demo and builds the clip the README shows.
 *
 *   node scripts/utils/record_demo_clip.js [address]
 *
 * One take of the running deployment, in the dark theme: the landing, the
 * search with its map, a listing, the assistant answering. The camera is
 * stopped while a page loads or the model thinks, so the clip is as long as
 * what there is to see. Nothing is drawn over the interface but the pointer.
 *
 * Writes assets/clips/{demo.mp4,demo.gif,poster.png}. Needs ffmpeg.
 */
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const BASE = process.argv[2] || "https://demo.propvectorai.com";
const OUT = path.join(__dirname, "..", "..", "assets", "clips");
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), "demo-clip-"));
const SIZE = { width: 1280, height: 800 };
const FPS = 25;
const FADE = 0.35;
const ERROR_ANSWER = /could not answer|temporarily unavailable|rate limit|hourly limit|daily limit|I apologize/i;

const wait = (page, ms) => page.waitForTimeout(ms);

/** Records what the page paints between start() and stop(). */
class Camera {
  constructor(page, client) {
    this.page = page;
    this.client = client;
    this.scenes = [];
    this.frames = null;
    client.on("Page.screencastFrame", ({ data, metadata, sessionId }) => {
      client.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
      if (this.frames) this.frames.push({ data, at: metadata.timestamp });
    });
  }

  async start() {
    // The first frame is taken by hand: a page that stands still paints nothing.
    const still = await this.page.screenshot({ type: "jpeg", quality: 95 });
    this.frames = [{ data: still.toString("base64"), at: Date.now() / 1000 }];
    await this.client.send("Page.startScreencast", {
      format: "jpeg",
      quality: 95,
      maxWidth: SIZE.width,
      maxHeight: SIZE.height,
    });
  }

  async stop() {
    const end = Date.now() / 1000;
    await this.client.send("Page.stopScreencast");
    this.scenes.push({ frames: this.frames, end });
    this.frames = null;
  }
}

async function movePointer(page, to, steps = 22) {
  const box = await to.boundingBox();
  const x = box.x + Math.min(box.width / 2, 260);
  const y = box.y + box.height / 2;
  await page.mouse.move(x, y, { steps });
}

function buildScene(scene, index) {
  const list = [];
  scene.frames.forEach((frame, i) => {
    const file = path.join(TMP, `s${index}-${String(i).padStart(5, "0")}.jpg`);
    fs.writeFileSync(file, Buffer.from(frame.data, "base64"));
    const next = i + 1 < scene.frames.length ? scene.frames[i + 1].at : scene.end;
    list.push(`file '${file.replace(/\\/g, "/")}'`, `duration ${Math.max(next - frame.at, 0.001).toFixed(4)}`);
    if (i + 1 === scene.frames.length) list.push(`file '${file.replace(/\\/g, "/")}'`);
  });
  const listFile = path.join(TMP, `s${index}.txt`);
  fs.writeFileSync(listFile, list.join("\n"));
  const out = path.join(TMP, `s${index}.mp4`);
  ffmpeg("-f", "concat", "-safe", "0", "-i", listFile, "-vf", `fps=${FPS},scale=${SIZE.width}:${SIZE.height},setsar=1,format=yuv420p`, "-t", (scene.end - scene.frames[0].at).toFixed(3), "-c:v", "libx264", "-crf", "12", out);
  return { out, seconds: Number(execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out])) };
}

function ffmpeg(...args) {
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...args], { stdio: "inherit" });
}

async function film() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: SIZE, locale: "en-US", colorScheme: "dark" });
  await context.addInitScript(() => {
    localStorage.setItem("onboarding-tour-dismissed-v1", "1");
    // A headless page paints no pointer, and without one a click is a jump.
    const draw = () => {
      if (document.getElementById("clip-pointer")) return;
      const dot = document.createElement("div");
      dot.id = "clip-pointer";
      dot.innerHTML =
        '<svg width="22" height="22" viewBox="0 0 22 22"><path d="M3 2l14 8.2-6.3 1.4L7.6 18z" fill="#fff" stroke="#000" stroke-width="1.3" stroke-linejoin="round"/></svg>';
      dot.style.cssText = "position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;transform:translate(-60px,-60px)";
      document.body.append(dot);
      const last = JSON.parse(sessionStorage.getItem("clip-pointer") || "null");
      if (last) dot.style.transform = `translate(${last[0]}px,${last[1]}px)`;
      addEventListener("mousemove", (event) => {
        dot.style.transform = `translate(${event.clientX}px,${event.clientY}px)`;
        sessionStorage.setItem("clip-pointer", JSON.stringify([event.clientX, event.clientY]));
      });
    };
    // The build stamp is there for the maintainer's address only.
    const style = document.createElement("style");
    style.textContent = '[data-bar-row] a[href*="/commit/"]{display:none!important}';
    new MutationObserver(() => {
      if (document.head && !style.isConnected) document.head.append(style);
    }).observe(document, { childList: true, subtree: true });
    new MutationObserver(() => document.body && draw()).observe(document, { childList: true, subtree: true });
  });
  const page = await context.newPage();
  const camera = new Camera(page, await context.newCDPSession(page));

  // The cookie notice is answered before the camera runs.
  await page.goto(`${BASE}/en`, { waitUntil: "load" });
  await page.getByRole("button", { name: "Reject" }).click({ timeout: 8000 }).catch(() => {});
  await page.goto(`${BASE}/en`, { waitUntil: "load" });
  await wait(page, 1500);
  await page.mouse.move(980, 420);
  await page.screenshot({ path: path.join(OUT, "poster.png") });

  // 1 - the landing, and the question it carries
  await camera.start();
  await wait(page, 1300);
  const submit = page.locator('form button[type="submit"]').first();
  await movePointer(page, submit, 30);
  await wait(page, 450);
  await camera.stop();
  await submit.click();

  // 2 - the answers, in the list and on the map
  await page.waitForURL(/\/search/);
  await page.getByTestId("property-card").first().waitFor({ timeout: 60000 });
  await page.locator(".map-marker").first().waitFor({ timeout: 60000 });
  await wait(page, 4500);
  await camera.start();
  await wait(page, 900);
  for (const row of [0, 1, 2]) {
    await movePointer(page, page.getByTestId("property-card").nth(row), 14);
    await wait(page, 750);
  }
  await camera.stop();

  // 3 - one listing, down to its numbers
  await page.getByTestId("property-card").nth(1).getByRole("link").first().click();
  await page.waitForURL(/\/property\//);
  await page.locator("h1").first().waitFor();
  await page.getByTestId("neighborhood-summary").locator("p").first().waitFor({ timeout: 30000 }).catch(() => {});
  await wait(page, 2500);
  // Beside the map: a wheel over it asks for Ctrl.
  await page.mouse.move(1130, 430);
  await camera.start();
  await wait(page, 900);
  for (let i = 0; i < 26; i += 1) {
    await page.mouse.wheel(0, 22);
    await wait(page, 34);
  }
  await wait(page, 1100);
  await camera.stop();

  // 4 - the assistant: the question, then the answer with its sources
  // In a tab of its own: the map's canvas and a long answer were too much for one.
  const scenes = camera.scenes;
  await page.close();
  const chat = await context.newPage();
  const second = new Camera(chat, await context.newCDPSession(chat));
  await chat.goto(`${BASE}/en/chat`, { waitUntil: "load" });
  const input = chat.getByTestId("chat-input");
  await input.waitFor();
  await wait(chat, 1500);
  await second.start();
  await wait(chat, 300);
  await input.pressSequentially("Find a 2-bedroom apartment in Krakow under 500000 PLN", { delay: 26 });
  await wait(chat, 250);
  await chat.keyboard.press("Enter");
  await wait(chat, 500);
  await second.stop();
  const answer = chat.getByTestId("chat-assistant-message").last();
  await answer.locator("details ol li").first().waitFor({ state: "attached", timeout: 120000 });
  await wait(chat, 1500);
  const said = await answer.innerText();
  if (ERROR_ANSWER.test(said)) throw new Error(`the assistant did not answer: ${said.slice(0, 160)}`);
  await second.start();
  await wait(chat, 1300);
  await movePointer(chat, answer.locator("details summary").first(), 18);
  await wait(chat, 250);
  await answer.locator("details summary").first().click();
  await wait(chat, 1900);
  await second.stop();

  await browser.close();
  return [...scenes, ...second.scenes];
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  const parts = (await film()).map(buildScene);
  const inputs = parts.flatMap((part) => ["-i", part.out]);
  let offset = 0;
  let last = "[0:v]";
  const chain = parts.slice(1).map((_, i) => {
    offset += parts[i].seconds - FADE;
    const label = `[x${i}]`;
    const step = `${last}[${i + 1}:v]xfade=transition=fade:duration=${FADE}:offset=${offset.toFixed(3)}${label}`;
    last = label;
    return step;
  });
  const mp4 = path.join(OUT, "demo.mp4");
  ffmpeg(...inputs, "-filter_complex", chain.join(";"), "-map", last, "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4);
  // The GIF is what a README plays by itself.
  ffmpeg("-i", mp4, "-vf", "fps=12,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0", path.join(OUT, "demo.gif"));
  for (const name of ["demo.mp4", "demo.gif", "poster.png"]) {
    console.log(name.padEnd(12), `${(fs.statSync(path.join(OUT, name)).size / 1048576).toFixed(2)} MB`);
  }
  console.log("seconds", parts.map((part) => part.seconds.toFixed(1)).join(" + "));
  fs.rmSync(TMP, { recursive: true, force: true });
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
