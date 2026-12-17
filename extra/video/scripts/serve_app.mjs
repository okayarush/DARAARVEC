// Serves the freshly built UI (footage/_appbuild) and proxies /api to the film's own app server (:8001).
import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const ROOT = path.resolve("footage/_appbuild"), API = 8001, PORT = 5180;
const types = { ".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".woff2": "font/woff2", ".png": "image/png", ".svg": "image/svg+xml", ".json": "application/json" };
http.createServer((req, res) => {
  if (req.url.startsWith("/api")) {
    const p = http.request({ host: "127.0.0.1", port: API, path: req.url, method: req.method, headers: req.headers }, (r) => { res.writeHead(r.statusCode, r.headers); r.pipe(res); });
    req.pipe(p); p.on("error", (e) => { res.writeHead(502); res.end(String(e)); }); return;
  }
  let f = path.join(ROOT, decodeURIComponent(req.url.split("?")[0]));
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(ROOT, "index.html");
  res.writeHead(200, { "content-type": types[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(res);
}).listen(PORT, () => console.log("serving on", PORT));
