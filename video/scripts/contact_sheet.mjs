// node scripts/contact_sheet.mjs <out.jpg> <cols> <img...>  — tiles images into one review sheet (no extra deps)
import { chromium } from "playwright"; import path from "node:path"; import fs from "node:fs";
const [out, cols, ...imgs] = process.argv.slice(2);
const w = 1920, cw = w / +cols, rows = Math.ceil(imgs.length / cols), ch = cw * 9 / 16;
const html = `<body style="margin:0;background:#000;display:grid;grid-template-columns:repeat(${cols},${cw}px)">${imgs.map((f) =>
  `<div style="position:relative;height:${ch}px"><img src="file://${path.resolve(f)}" style="width:100%;height:100%;object-fit:cover"><span style="position:absolute;left:4px;top:2px;color:#ff0;font:12px monospace;background:#000a">${path.basename(path.dirname(f))}/${path.basename(f)}</span></div>`).join("")}</body>`;
const tmp = out.replace(/\.\w+$/, ".html"); fs.writeFileSync(tmp, html);
const b = await chromium.launch({ channel: "chromium" }); const p = await b.newPage({ viewport: { width: w, height: Math.ceil(rows * ch) } });
await p.goto("file://" + path.resolve(tmp)); await p.waitForLoadState("load"); await p.waitForTimeout(300);
await p.screenshot({ path: out, type: "jpeg", quality: 80, fullPage: true }); await b.close();
