// Build DaraarVec_BharatGen_Embeddathon.pptx from spec.json (written by render_deck.mjs).
// Each slide = full-bleed "art" picture (illustrations, rules, panels; no text) + native, editable
// text boxes + native screenshot pictures + native charts. Speaker notes from notes.json.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const spec = JSON.parse(fs.readFileSync(path.join(__dirname, "spec.json"), "utf8"));
const notes = JSON.parse(fs.readFileSync(path.join(__dirname, "notes.json"), "utf8"));
const charts = JSON.parse(fs.readFileSync(path.join(__dirname, "charts.json"), "utf8"));

const IN = (px) => px / 144;           // 1920 px  = 13.333 in
const PT = (px) => px * 0.5;           // 1 px     = 0.5 pt at this scale
const hex = (rgb) => {
  const m = rgb.match(/\d+(\.\d+)?/g).map(Number);
  return m.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, "0")).join("").toUpperCase();
};
const FONT = { "Anton": "Anton", "Archivo": "Archivo", "JetBrains Mono": "JetBrains Mono", "JBM": "JetBrains Mono" };
function faceFor(text, family) {
  if (/[઀-૿]/.test(text)) return "Noto Sans Gujarati";
  if (/[ऀ-ॿ]/.test(text)) return "Noto Sans Devanagari";
  if (/[஀-௿]/.test(text)) return "Noto Sans Tamil";
  if (/[؀-ۿ]/.test(text)) return "Noto Naskh Arabic";
  return FONT[family] || "Archivo";
}

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.title = "DaraarVec — Cross-Lingual Structural Decay & Collapse Radar";
pres.subject = "BharatGen Embeddathon 2026, IIT Bombay";
pres.author = "Team GODDAMN";
pres.company = "Team GODDAMN";

const C = { ink: "0D0C0B", paper: "EEE8DE", paper2: "E4DDD1", o: "FF4B00", grey: "8A837A", mid: "5A544D" };

spec.slides.forEach((s, i) => {
  const n = String(i + 1).padStart(2, "0");
  const slide = pres.addSlide();
  slide.background = { color: s.dark ? C.ink : C.paper };
  slide.addImage({ path: path.join(ROOT, "presentation_assets/art", `slide_${n}.png`), x: 0, y: 0, w: 13.333, h: 7.5,
    altText: `Slide ${i + 1} illustration layer`, objectName: "Art layer" });

  for (const im of s.images)
    slide.addImage({ path: im.src, x: IN(im.x), y: IN(im.y), w: IN(im.w), h: IN(im.h), altText: im.alt || "DaraarVec app screenshot",
      objectName: im.alt || "Screenshot" });

  // Charts are drawn as native, editable shapes (Keynote drops pptxgenjs chart parts entirely),
  // using exactly the geometry of the HTML/SVG version in build_deck.py.
  const line = (x1, y1, x2, y2, color, wpx, name) => slide.addShape(pres.ShapeType.line, {
    x: IN(Math.min(x1, x2)), y: IN(Math.min(y1, y2)), w: IN(Math.abs(x2 - x1)) || 0.001, h: IN(Math.abs(y2 - y1)) || 0.001,
    flipV: (y2 < y1) !== (x2 < x1), line: { color, width: PT(wpx) }, objectName: name });
  const label = (text, x, y, w, h, o) => slide.addText(text, { x: IN(x), y: IN(y), w: IN(w), h: IN(h), margin: 0, isTextBox: true,
    valign: "middle", fontFace: "JetBrains Mono", fontSize: 7.5, color: C.mid, ...o });
  for (const ch of s.charts) {
    const ox = ch.x, oy = ch.y, w = ch.w, h = ch.h;
    if (ch.id === "sweep") {
      const keys = Object.keys(charts.sweep), taus = keys.map(Number);
      const pl = 54, pr = 34, pt = 20, pb = 44;
      const X = (t) => ox + pl + (w - pl - pr) * t / 0.35, Y = (v) => oy + pt + (h - pt - pb) * (1 - (v - 0.5) / 0.5);
      for (const v of [0.5, 0.75, 1.0]) {
        line(ox + pl, Y(v), ox + w - pr, Y(v), "CFC8BC", 1, "Gridline");
        label(v.toFixed(2), ox, Y(v) - 10, pl - 8, 20, { align: "right" });
      }
      for (const t of taus) label("τ " + t.toFixed(2), X(t) - 40, oy + h - 26, 80, 20, { align: "center" });
      for (const [key, col, nm] of [["p", C.ink, "Precision"], ["r", C.o, "Recall"]]) {
        const pts = keys.map((k) => [X(Number(k)), Y(charts.sweep[k][key])]);
        for (let k = 0; k + 1 < pts.length; k++) line(...pts[k], ...pts[k + 1], col, 3, nm + " line");
        for (const [x, y] of pts) slide.addShape(pres.ShapeType.ellipse, { x: IN(x - 5), y: IN(y - 5), w: IN(10), h: IN(10),
          fill: { color: col }, line: { color: col, width: 0.5 }, objectName: nm + " point" });
      }
      const last = taus[taus.length - 1];
      label("PRECISION", X(last) - 120, Y(1.0) + 8, 110, 20, { align: "right", color: C.ink, bold: true });
      label("RECALL", X(last) - 120, Y(charts.sweep[keys[keys.length - 1]].r) - 6, 110, 20, { align: "right", color: C.o, bold: true });
    } else if (ch.id === "langs") {
      const n = charts.langs.length, bh = (h - 20) / n;
      charts.langs.forEach(([name, a], k) => {
        const y = oy + 10 + k * bh, bw = (w - 260) * a;
        slide.addText(name, { x: IN(ox), y: IN(y), w: IN(150), h: IN(bh), margin: 0, isTextBox: true, valign: "middle", align: "right",
          fontFace: "Archivo", fontSize: 10, color: C.ink });
        slide.addShape(pres.ShapeType.rect, { x: IN(ox + 164), y: IN(y + bh * 0.2), w: IN(bw), h: IN(bh * 0.6), fill: { color: C.ink },
          line: { color: C.ink, width: 0 }, objectName: `Accuracy bar ${name}` });
        label(a.toFixed(2), ox + 164 + bw + 10, y, 70, bh, { color: C.ink, fontSize: 8.5 });
      });
    }
  }

  for (const t of s.texts) {
    if (!t.paras.some((p) => p.length)) continue;
    const runs = [];
    t.paras.forEach((p, pi) => {
      p.forEach((r, ri) => {
        const o = {
          fontFace: faceFor(r.text, r.family), fontSize: PT(r.size), bold: r.weight >= 600, italic: r.italic,
          color: hex(r.color), charSpacing: r.ls ? PT(r.ls) : 0,
        };
        if (ri === p.length - 1 && pi < t.paras.length - 1) o.breakLine = true;
        runs.push({ text: r.text, options: o });
      });
    });
    const single = t.lines <= t.paras.length;          // never wraps on its own: only explicit breaks
    const grow = single ? 0.10 : 0.04;
    let x = t.x, w = t.w * (1 + grow);
    if (t.align === "right") x -= t.w * grow;
    if (t.align === "center") x -= (t.w * grow) / 2;
    const maxSize = Math.max(...t.paras.flat().map((r) => r.size));
    let y = t.y, lh = t.lh;
    if (t.lines === 1 && t.paras.length === 1 && lh > 1.35 * maxSize) {   // centre a short line in a tall line box
      y += (lh - 1.2 * maxSize) / 2; lh = 1.2 * maxSize;
    }
    slide.addText(runs, {
      x: IN(x), y: IN(y), w: IN(w), h: IN(Math.max(t.h, lh) + 6), margin: 0, valign: "top", align: t.align === "justify" ? "left" : t.align,
      lineSpacing: PT(lh), wrap: !single, isTextBox: true, autoFit: false, fit: "none",
      objectName: t.paras.flat().map((r) => r.text).join(" ").slice(0, 40),
    });
  }
  slide.addNotes(notes[String(i + 1)]);
});

pres.writeFile({ fileName: path.join(ROOT, "DaraarVec_BharatGen_Embeddathon.pptx") }).then((f) => console.log("wrote", f));
