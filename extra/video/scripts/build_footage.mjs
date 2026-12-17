// Picks one real screencast frame per output frame for every EDL clip and hard-links it into public/footage/<clip>/NNNN.jpg.
// Frame rule: the latest captured frame at or before the sampled source time (screencast emits only on change).
import fs from "node:fs"; import path from "node:path";
const edl = JSON.parse(fs.readFileSync("assets/edl.json"));
for (const c of edl.clips) {
  const tm = JSON.parse(fs.readFileSync(`footage/${c.shot}/timing.json`)).frames;
  const dir = `public/footage/${c.id}`; fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  for (let i = 0; i < c.frames; i++) {
    const t = c.srcStart + (c.srcEnd - c.srcStart) * (i / Math.max(1, c.frames - 1));
    let f = tm[0]; for (const q of tm) { if (q.t <= t) f = q; else break; }
    fs.linkSync(path.resolve(`footage/${c.shot}/${f.file}`), `${dir}/${String(i).padStart(4, "0")}.jpg`);
  }
  console.log(c.id, c.frames, "frames");
}
