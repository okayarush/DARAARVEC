import { chromium } from "playwright";
const out = process.argv[2];
const routes = ["lab?b=replay", "genealogy?b=replay&a=MORBI_JHULTO_PUL", "fingerprint?b=replay&a=MORBI_JHULTO_PUL", "inspection?b=replay&a=MORBI_JHULTO_PUL", "replay?b=replay", "eval?b=replay", "implementation?b=replay", "command?b=replay&a=MORBI_JHULTO_PUL"];
const b = await chromium.launch({ channel: "chromium" });
const ctx = await b.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await ctx.addInitScript(() => localStorage.setItem("dv.tour.v1", "done"));
const p = await ctx.newPage();
for (const r of routes) {
  await p.goto(`http://localhost:5180/#/${r}`); await p.waitForTimeout(3500);
  const h = await p.evaluate(() => document.querySelector(".main")?.scrollHeight);
  await p.screenshot({ path: `${out}/${r.split("?")[0]}.png` });
  console.log(r, "mainScrollHeight", h);
}
await b.close();
