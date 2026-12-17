import { createReadStream, existsSync, mkdtempSync, readFileSync, rmSync, statSync } from "node:fs";
import { createServer } from "node:https";
import { request as httpRequest } from "node:http";
import { tmpdir } from "node:os";
import { basename, dirname, extname, join, resolve, sep } from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

// A loopback-only origin for production assets and the optional Docker smoke proxy.
const origin = new URL(process.env.IPRM_E2E_BASE_URL ?? "https://invalid.invalid");
if (origin.protocol !== "https:" || origin.hostname !== "127.0.0.1" || !origin.port || origin.pathname !== "/" || origin.search || origin.hash || origin.username || origin.password) {
  throw new Error("IPRM_E2E_BASE_URL phải là https://127.0.0.1:<cổng thử>.");
}
const upstream = process.env.IPRM_V3_HTTP_UPSTREAM ? new URL(process.env.IPRM_V3_HTTP_UPSTREAM) : null;
const apiUpstream = process.env.IPRM_V3_API_UPSTREAM ? new URL(process.env.IPRM_V3_API_UPSTREAM) : null;
for (const [name, target] of [["IPRM_V3_HTTP_UPSTREAM", upstream], ["IPRM_V3_API_UPSTREAM", apiUpstream]]) {
  if (target && (target.protocol !== "http:" || target.hostname !== "127.0.0.1" || !target.port || target.pathname !== "/" || target.search || target.hash || target.username || target.password)) {
    throw new Error(`${name} phải là http://127.0.0.1:<cổng thử>.`);
  }
}
const root = fileURLToPath(new URL("../dist/", import.meta.url));
if (!upstream && !existsSync(join(root, "index.html"))) throw new Error("Thiếu build production trong frontend/dist.");

const temporary = mkdtempSync(join(tmpdir(), "iprm-v3-https-"));
let key, cert;
try {
  const keyPath = join(temporary, "key.pem"), certPath = join(temporary, "cert.pem");
  execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-keyout", keyPath, "-out", certPath, "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1"], { stdio: "ignore" });
  key = readFileSync(keyPath);
  cert = readFileSync(certPath);
} finally {
  if (dirname(resolve(temporary)) !== resolve(tmpdir()) || !basename(temporary).startsWith("iprm-v3-https-")) {
    throw new Error("Đường dẫn dọn chứng chỉ thử không hợp lệ.");
  }
  rmSync(temporary, { recursive: true, force: true });
}

const mime = { ".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css", ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon" };
const server = createServer({ key, cert }, (req, res) => {
  const target = apiUpstream && req.url?.startsWith("/api/") ? apiUpstream : upstream;
  if (target) {
    const proxy = httpRequest({ hostname: target.hostname, port: target.port, method: req.method, path: req.url, headers: req.headers }, (response) => {
      res.writeHead(response.statusCode ?? 502, response.headers);
      response.pipe(res);
    });
    proxy.on("error", () => { if (!res.headersSent) res.writeHead(502); res.end(); });
    req.pipe(proxy);
    return;
  }
  let pathname;
  try { pathname = decodeURIComponent(new URL(req.url ?? "/", origin).pathname); }
  catch { res.writeHead(400).end(); return; }
  const candidate = resolve(root, `.${pathname}`);
  if (candidate !== resolve(root) && !candidate.startsWith(resolve(root) + sep)) { res.writeHead(403).end(); return; }
  if (pathname.startsWith("/api/")) { res.writeHead(404).end(); return; }
  const file = existsSync(candidate) && statSync(candidate).isFile() ? candidate : join(root, "index.html");
  res.writeHead(200, { "content-type": mime[extname(file)] ?? "application/octet-stream", "cache-control": "no-store" });
  createReadStream(file).on("error", () => res.destroy()).pipe(res);
});
server.on("error", (error) => { console.error(error.message); process.exitCode = 1; });
server.listen(Number(origin.port), "127.0.0.1", () => console.log(`V3 HTTPS ready at ${origin.origin}`));
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => { server.close(); server.closeAllConnections(); });
}
