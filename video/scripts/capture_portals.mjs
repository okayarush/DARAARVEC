// Captures REAL public grievance-portal pages as 3840×2160 stills (deviceScaleFactor 2) + element boxes for framing.
// Read-only: pages are loaded and photographed; nothing is typed, submitted or logged into.
// Output: footage/portals/<id>.png + footage/portals/portals.json (url, captured_at, title, boxes in CSS px).
import { chromium } from "playwright";
import fs from "node:fs";

const OUT = "footage/portals";
fs.mkdirSync(OUT, { recursive: true });
const SHOTS = [
  { id: "mh_home_en", url: "https://grievances.maharashtra.gov.in/en",
    find: { pending: "If your grievance is not resolved within 21 days", register: "Register Grievance", header: "header" } },
  { id: "mh_home_mr", url: "https://grievances.maharashtra.gov.in/mr",
    find: { pending: "२१ दिवसांमध्ये", token: "टोकन नंबर", register: "तक्रार नोंदवा", header: "header" } },
  { id: "cpgrams_home", url: "https://pgportal.gov.in/",
    find: { header: "header", about: "ABOUT CPGRAMS", lodge: "Grievance" } },
];

const browser = await chromium.launch({ channel: "chromium", args: ["--force-device-scale-factor=2"] });
const meta = {};
for (const s of SHOTS) {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2, locale: "en-IN" });
  const p = await ctx.newPage();
  try {
    await p.goto(s.url, { timeout: 45000, waitUntil: "load" }); await p.waitForTimeout(3500);
    const boxes = await p.evaluate((find) => {
      const out = {};
      for (const [k, q] of Object.entries(find)) {
        let el = null;
        if (q === "header") el = document.querySelector("header, .header, #header, nav");
        else {
          const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
          while (w.nextNode()) if (w.currentNode.textContent.includes(q)) { el = w.currentNode.parentElement; break; }
        }
        if (el) { const r = el.getBoundingClientRect(); out[k] = { x: r.x, y: r.y + scrollY, w: r.width, h: r.height, text: (el.innerText || "").slice(0, 300) }; }
      }
      return out;
    }, s.find);
    // scroll so the most important block is in view, then photograph the viewport
    const target = boxes.pending || boxes.about;
    const scrollTo = target && target.y > 900 ? Math.max(0, target.y - 540) : 0;
    await p.evaluate((y) => scrollTo(0, y), scrollTo); await p.waitForTimeout(1200);
    await p.screenshot({ path: `${OUT}/${s.id}.png` });
    if (scrollTo) { await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(800); await p.screenshot({ path: `${OUT}/${s.id}_top.png` }); }
    meta[s.id] = { url: p.url(), title: await p.title(), captured_at: new Date().toISOString(), scrollY: scrollTo, boxes };
    console.log(s.id, "ok", p.url(), JSON.stringify(Object.fromEntries(Object.entries(boxes).map(([k, v]) => [k, [v.x, v.y, v.w, v.h].map(Math.round)]))));
  } catch (e) { console.log(s.id, "FAILED", e.message.split("\n")[0]); meta[s.id] = { url: s.url, error: e.message.split("\n")[0] }; }
  await ctx.close();
}
meta.swagat_gujarat = { url: "https://swagat.gujarat.gov.in", note: "Not captured: the site serves a CAPTCHA firewall page to automated browsers. Shown by name only (source: web/src/data/states.ts registry)." };
fs.writeFileSync(`${OUT}/portals.json`, JSON.stringify(meta, null, 1));
await browser.close();
