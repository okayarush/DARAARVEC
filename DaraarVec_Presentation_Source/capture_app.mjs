// Captures unaltered screenshots of the running DaraarVec app (server on :8011, cached vectors, 0 model calls).
import { createRequire } from "module"; import path from "path"; import { fileURLToPath } from "url";
const here = path.dirname(fileURLToPath(import.meta.url));
const { chromium } = createRequire(path.join(here, "../video/package.json"))("playwright");
const exe = process.env.CHROMIUM_PATH || path.join(process.env.HOME, "Library/Caches/ms-playwright/chromium-1194/chrome-mac/Chromium.app/Contents/MacOS/Chromium");
const base = process.env.APP || "http://localhost:8011";
const shots = (process.argv[2] ? process.argv.slice(2) : ["command?b=demo", "triage?b=demo", "nearmiss?b=replay&a=MORBI_JHULTO_PUL", "blackbox?b=replay&a=MORBI_JHULTO_PUL", "lab?b=replay", "replay?b=replay&a=MORBI_JHULTO_PUL", "eval?b=replay", "fingerprint?b=replay&a=MORBI_JHULTO_PUL", "genealogy?b=replay&a=MORBI_JHULTO_PUL", "implementation?b=replay"]);
const b = await chromium.launch({ executablePath: exe });
const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
for (const s of shots) {
  await p.goto(`${base}/#/${s}`, { waitUntil: "networkidle" });
  await p.waitForTimeout(2500);
  await p.keyboard.press("Escape"); await p.waitForTimeout(1200);
  const name = s.split("?")[0];
  await p.screenshot({ path: path.join(here, "../presentation_assets/app", `${name}.png`) });
  console.log("captured", name);
}
await b.close();
