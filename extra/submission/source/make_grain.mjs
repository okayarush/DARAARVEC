// Renders a 320×320 paper-grain tile once (submission/assets/grain.png); the dossier tiles it.
import { createRequire } from "module"; import path from "path"; import { fileURLToPath } from "url";
const here = path.dirname(fileURLToPath(import.meta.url));
const { chromium } = createRequire(path.join(here, "../../video/package.json"))("playwright");
const exe = process.env.CHROMIUM_PATH || path.join(process.env.HOME, "Library/Caches/ms-playwright/chromium-1194/chrome-mac/Chromium.app/Contents/MacOS/Chromium");
const b = await chromium.launch({ executablePath: exe });
const p = await b.newPage({ viewport: { width: 320, height: 320 } });
await p.setContent(`<body style="margin:0;background:transparent"><svg width="320" height="320"><filter id="g"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" stitchTiles="stitch"/><feColorMatrix values="0 0 0 0 .35  0 0 0 0 .3  0 0 0 0 .25  0 0 0 .55 0"/></filter><rect width="320" height="320" filter="url(#g)"/></svg></body>`);
await p.screenshot({ path: path.join(here, "../assets/grain.png"), omitBackground: true });
await b.close();
