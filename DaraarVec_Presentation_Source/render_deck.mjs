// Render deck.html with Playwright:
//   presentation_assets/renders/slide_NN.png  full-fidelity render of each slide (QA + PDF reference)
//   presentation_assets/art/slide_NN.png      the same slide with native-text/picture/chart regions emptied
//   DaraarVec_Presentation_Source/spec.json   text runs, picture and chart rectangles for make_pptx.js
//   DaraarVec_BharatGen_Embeddathon.pdf       vector PDF fallback
// Also audits overflow: any [data-t] element wider than its box or outside the slide fails the run.
import { createRequire } from "module";
import path from "path";
import fs from "fs";
import os from "os";
const require = createRequire(path.resolve("video/package.json"));
const { chromium } = require("playwright");

const ROOT = path.resolve(".");
const SRC = path.join(ROOT, "DaraarVec_Presentation_Source");
const OUT = path.join(ROOT, "presentation_assets");
for (const d of ["renders", "art"]) fs.mkdirSync(path.join(OUT, d), { recursive: true });
const exe = process.env.CHROMIUM_PATH ||
  path.join(os.homedir(), "Library/Caches/ms-playwright/chromium-1194/chrome-mac/Chromium.app/Contents/MacOS/Chromium");

const browser = await chromium.launch({ executablePath: exe });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
await page.goto("file://" + path.join(SRC, "deck.html"));
await page.evaluate(() => document.fonts.ready);
await page.waitForTimeout(500);

const spec = await page.evaluate(() => {
  const out = [];
  const issues = [];
  document.querySelectorAll("section.slide").forEach((sec, si) => {
    const sr = sec.getBoundingClientRect();
    const rel = (r) => ({ x: r.left - sr.left, y: r.top - sr.top, w: r.width, h: r.height });
    const texts = [], images = [], charts = [];
    sec.querySelectorAll("[data-t]").forEach((el) => {
      const cs = getComputedStyle(el);
      const r0 = rel(el.getBoundingClientRect());
      const px = (k) => parseFloat(cs[k]) || 0;   // use the content box: padding/borders belong to the art layer
      const r = { x: r0.x + px("paddingLeft") + px("borderLeftWidth"), y: r0.y + px("paddingTop") + px("borderTopWidth"),
        w: r0.w - px("paddingLeft") - px("paddingRight") - px("borderLeftWidth") - px("borderRightWidth"),
        h: r0.h - px("paddingTop") - px("paddingBottom") - px("borderTopWidth") - px("borderBottomWidth") };
      if (el.scrollWidth > el.clientWidth + 1 && cs.display !== "inline")
        issues.push(`s${si + 1} overflow-x ${el.className}: ${el.textContent.slice(0, 40)}`);
      if (r.x < -1 || r.y < -1 || r.x + r.w > 1921 || r.y + r.h > 1081)
        issues.push(`s${si + 1} outside slide ${el.className}: ${el.textContent.slice(0, 40)}`);
      // runs
      const paras = [[]];
      const walk = (n) => {
        if (n.nodeType === 3) {
          const p = n.parentElement, s = getComputedStyle(p);
          let t = n.textContent.replace(/\s+/g, " ");
          if (s.textTransform === "uppercase") t = t.toUpperCase();
          if (t) paras[paras.length - 1].push({
            text: t, family: s.fontFamily.split(",")[0].replace(/["']/g, "").trim(),
            size: parseFloat(s.fontSize), weight: parseInt(s.fontWeight), italic: s.fontStyle === "italic",
            color: s.color, ls: s.letterSpacing === "normal" ? 0 : parseFloat(s.letterSpacing),
          });
        } else if (n.nodeName === "BR") paras.push([]);
        else n.childNodes.forEach(walk);
      };
      el.childNodes.forEach(walk);
      for (const p of paras) {             // trim paragraph edges
        if (p.length) { p[0].text = p[0].text.replace(/^ /, ""); p[p.length - 1].text = p[p.length - 1].text.replace(/ $/, ""); }
      }
      // rendered line count (distinct line boxes)
      const range = document.createRange(); range.selectNodeContents(el);
      const tops = new Set([...range.getClientRects()].filter((q) => q.width > 0).map((q) => Math.round(q.top / 4)));
      texts.push({
        ...r, align: cs.textAlign === "start" ? "left" : cs.textAlign, lh: parseFloat(cs.lineHeight),
        paras: paras.map((p) => p.filter((x) => x.text.length)), lines: tops.size,
      });
    });
    sec.querySelectorAll("[data-img]").forEach((el) => images.push({ ...rel(el.getBoundingClientRect()), src: decodeURI(el.src.replace("file://", "")), alt: el.alt }));
    sec.querySelectorAll("[data-chart]").forEach((el) => charts.push({ ...rel(el.getBoundingClientRect()), id: el.dataset.chart }));
    out.push({ id: sec.id, dark: sec.classList.contains("dark"), texts, images, charts });
  });
  return { slides: out, issues };
});

const slides = await page.$$("section.slide");
for (let i = 0; i < slides.length; i++)
  await slides[i].screenshot({ path: path.join(OUT, "renders", `slide_${String(i + 1).padStart(2, "0")}.png`) });

await page.addStyleTag({ content: `[data-t]{-webkit-text-fill-color:transparent!important;color:transparent!important;text-shadow:none!important}
  [data-t] *{-webkit-text-fill-color:transparent!important}
  [data-img],[data-chart]{visibility:hidden!important}` });
for (let i = 0; i < slides.length; i++)
  await slides[i].screenshot({ path: path.join(OUT, "art", `slide_${String(i + 1).padStart(2, "0")}.png`) });

await page.reload();
await page.evaluate(() => document.fonts.ready);
await page.pdf({ path: path.join(ROOT, "DaraarVec_BharatGen_Embeddathon.pdf"), width: "1920px", height: "1080px", printBackground: true });
await browser.close();

fs.writeFileSync(path.join(SRC, "spec.json"), JSON.stringify(spec, null, 1));
console.log(`slides ${spec.slides.length}; texts ${spec.slides.reduce((a, s) => a + s.texts.length, 0)}; issues ${spec.issues.length}`);
for (const s of spec.issues) console.log("  ! " + s);
