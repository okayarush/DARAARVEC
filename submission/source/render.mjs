// Renders submission/source/dossier.html → submission/DaraarVec_Project_Information.pdf (+ PNG previews).
// Uses the Playwright install in video/node_modules:  node submission/source/render.mjs
import { createRequire } from "module";
import path from "path";
import { fileURLToPath } from "url";
const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(here, "../../video/package.json"));
const { chromium } = require("playwright");

const sub = path.resolve(here, "..");
const exe = process.env.CHROMIUM_PATH || path.join(process.env.HOME, "Library/Caches/ms-playwright/chromium-1194/chrome-mac/Chromium.app/Contents/MacOS/Chromium");
const browser = await chromium.launch({ executablePath: exe });
const page = await browser.newPage({ viewport: { width: 1588, height: 1123 }, deviceScaleFactor: 2 });
await page.goto("file://" + path.join(here, "dossier.html"), { waitUntil: "networkidle" });
await page.evaluate(() => document.fonts.ready);

// overflow audit: any element whose box escapes its page
const issues = await page.evaluate(() => {
  const out = [];
  document.querySelectorAll(".page").forEach((pg, i) => {
    const pr = pg.getBoundingClientRect();
    pg.querySelectorAll("*").forEach((el) => {
      if (el.closest(".shot") || el.closest("svg")) return;
      const r = el.getBoundingClientRect();
      if (r.width && (r.bottom > pr.bottom + 0.5 || r.right > pr.right + 0.5))
        out.push(`p${i + 1} ${el.tagName}.${el.className} bottom+${(r.bottom - pr.bottom).toFixed(0)} right+${(r.right - pr.right).toFixed(0)}`);
      if (el.scrollHeight > el.clientHeight + 2 && getComputedStyle(el).overflow === "hidden" && !el.classList.contains("page"))
        out.push(`p${i + 1} clipped ${el.tagName}.${el.className} ${el.scrollHeight}>${el.clientHeight}`);
    });
  });
  return out;
});
console.log(issues.length ? issues.slice(0, 40).join("\n") : "no overflow");

const pages = await page.$$(".page");
for (let i = 0; i < pages.length; i++) await pages[i].screenshot({ path: path.join(sub, "diagrams", `preview_page${i + 1}.png`) });
await page.pdf({ path: path.join(sub, "DaraarVec_Project_Information.pdf"), width: "420mm", height: "297mm", printBackground: true, preferCSSPageSize: true });
await browser.close();
console.log("pages:", pages.length);
