// node scripts/sheet_range.mjs <shot> <t0> <t1> <n> <out.jpg> — contact sheet of a shot between t0..t1 seconds (labels = t)
import fs from "node:fs"; import { execFileSync } from "node:child_process";
const [shot, t0, t1, n, out] = process.argv.slice(2);
const tm = JSON.parse(fs.readFileSync(`footage/${shot}/timing.json`)).frames;
const at = (t) => tm.reduce((b, f) => (Math.abs(f.t - t) < Math.abs(b.t - t) ? f : b));
const files = Array.from({ length: +n }, (_, i) => { const t = +t0 + (i * (t1 - t0)) / (n - 1); const f = at(t); return `footage/${shot}/${f.file}`; });
console.log(files.map((f) => { const x = tm.find((q) => f.endsWith(q.file)); return `${x.file}@${x.t.toFixed(2)}`; }).join(" "));
execFileSync("node", ["scripts/contact_sheet.mjs", out, "3", ...files]);
