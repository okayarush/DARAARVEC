// Records REAL footage of the running DaraarVec app (served by scripts/serve_app.mjs on :5180 → API :8001).
// CDP Page.startScreencast at deviceScaleFactor 2 → 3840×2160 JPEG frames + wall-clock timestamps.
// Usage: node scripts/capture.mjs [shot ...]   (default: all shots)
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const BASE = "http://localhost:5180/#/";
const OUT = path.resolve("footage");
// Hand-authored SYNTHETIC Gujarati report (≈ "Rust on the bridge's main cable; two wires have snapped").
// Novel sentence → not in the vector cache → one genuine live Param 2 call on camera.
const LIVE_TEXT = process.env.LIVE_TEXT || "પુલના મુખ્ય કેબલ પર કાટ લાગ્યો છે, બે તાર તૂટી ગયા છે";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function smoothScroll(page, to, ms = 1500) {
  await page.evaluate(async ([to, ms]) => {
    const el = document.querySelector(".main"); const from = el.scrollTop; const t0 = performance.now();
    await new Promise((res) => { const f = (t) => { const k = Math.min(1, (t - t0) / ms); const e = k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; el.scrollTop = from + (to - from) * e; k < 1 ? requestAnimationFrame(f) : res(); }; requestAnimationFrame(f); });
  }, [to, ms]);
}
const scrollToSel = (page, sel, offset = 0, ms = 1500) => page.evaluate(([s, o]) => {
  const el = document.querySelector(s); const m = document.querySelector(".main");
  return el ? el.getBoundingClientRect().top - m.getBoundingClientRect().top + m.scrollTop - o : 0;
}, [sel, offset]).then((y) => smoothScroll(page, y, ms));

const SHOTS = {
  async lab(p) {
    await p.goto(BASE + "lab?b=replay&a=MORBI_JHULTO_PUL"); await sleep(2500);
    await p.click("textarea.textarea"); await sleep(400);
    await p.keyboard.type(LIVE_TEXT, { delay: 70 }); await sleep(700);
    await p.click("button.btn.hot"); await sleep(5500);
    await smoothScroll(p, 520, 1800); await sleep(4000);
  },
  async genealogy(p) {
    await p.goto(BASE + "genealogy?b=replay&a=MORBI_JHULTO_PUL"); await sleep(2000);
    await smoothScroll(p, 330, 1200); await sleep(600);
    await p.click("button.play"); await sleep(15000);
  },
  async fingerprint(p) {
    await p.goto(BASE + "fingerprint?b=replay&a=MORBI_JHULTO_PUL"); await sleep(2000);
    await smoothScroll(p, 250, 1000); await sleep(400);
    // DOM click: starts playback without scrolling the radar out of frame
    await p.evaluate(() => document.querySelector("button.play")?.click()); await sleep(9000);
    await smoothScroll(p, 900, 2200); await sleep(3500);
  },
  async inspection(p) {
    await p.goto(BASE + "inspection?b=replay&a=MORBI_JHULTO_PUL"); await sleep(2500);
    await smoothScroll(p, 1100, 5000); await sleep(1500);
  },
  async replay(p) {
    await p.goto(BASE + "replay?b=replay&a=MORBI_JHULTO_PUL"); await sleep(2500);
    await smoothScroll(p, 410, 1200); await sleep(500);
    await p.click("button.play"); await sleep(18000);
  },
  async eval(p) {
    await p.goto(BASE + "eval?b=replay&a=MORBI_JHULTO_PUL"); await sleep(6000);
  },
  async implementation(p) {
    await p.goto(BASE + "implementation?b=replay&a=MORBI_JHULTO_PUL"); await sleep(2500);
    await scrollToSel(p, ".flow", 260, 2500); await sleep(6000);
  },
};

const want = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(SHOTS);
const browser = await chromium.launch({ channel: "chromium", args: ["--force-device-scale-factor=2"] });
for (const name of want) {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
  await ctx.addInitScript(() => localStorage.setItem("dv.tour.v1", "done"));
  const page = await ctx.newPage();
  // warm fonts/data with a throwaway load so the take starts on a settled page
  await page.goto(BASE + "command?b=replay&a=MORBI_JHULTO_PUL"); await sleep(2500);
  const dir = path.join(OUT, name); fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  const cdp = await ctx.newCDPSession(page);
  const frames = []; let n = 0; const t0 = Date.now();
  cdp.on("Page.screencastFrame", async (f) => {
    const file = `f${String(n++).padStart(5, "0")}.jpg`;
    fs.writeFileSync(path.join(dir, file), Buffer.from(f.data, "base64"));
    frames.push({ file, t: f.metadata.timestamp });
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: 3840, maxHeight: 2160, everyNthFrame: 1 });
  try { await SHOTS[name](page); } catch (e) { console.error(name, "FAILED", e.message); }
  await cdp.send("Page.stopScreencast"); await sleep(300);
  const ts0 = frames[0]?.t ?? 0;
  fs.writeFileSync(path.join(dir, "timing.json"), JSON.stringify({ shot: name, wall_s: (Date.now() - t0) / 1000, frames: frames.map((f) => ({ file: f.file, t: +(f.t - ts0).toFixed(4) })) }));
  console.log(name, frames.length, "frames over", frames.length ? (frames.at(-1).t - ts0).toFixed(1) : 0, "s");
  await ctx.close();
}
await browser.close();
