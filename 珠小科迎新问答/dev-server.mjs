import http from "node:http";
import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { onRequestPost, onRequestOptions } from "./functions/api/chat.js";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.PORT || 8788);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".webp": "image/webp",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".glb": "model/gltf-binary",
  ".wasm": "application/wasm",
  ".hdr": "application/octet-stream",
  ".svg": "image/svg+xml"
};

async function readRequestBody(req) {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  return Buffer.concat(chunks);
}

export function createDevServer(envOverrides = {}) {
  const env = {
    LLM_API_BASE: process.env.LLM_API_BASE || "",
    LLM_API_KEY: process.env.LLM_API_KEY || "",
    LLM_MODEL: process.env.LLM_MODEL || "gpt-4o-mini",
    ...envOverrides
  };

  return http.createServer(async (req, res) => {
    const reqUrl = new URL(req.url || "/", `http://${req.headers.host || "127.0.0.1"}`);
    if (reqUrl.pathname === "/api/chat") {
      if (req.method === "OPTIONS") {
        const cfRes = await onRequestOptions();
        res.writeHead(cfRes.status, Object.fromEntries(cfRes.headers.entries()));
        res.end();
        return;
      }
      if (req.method === "POST") {
        const rawBody = await readRequestBody(req);
        const cfReq = new Request(reqUrl.toString(), {
          method: "POST",
          headers: req.headers,
          body: rawBody
        });
        const cfRes = await onRequestPost({ request: cfReq, env });
        const outBuf = Buffer.from(await cfRes.arrayBuffer());
        res.writeHead(cfRes.status, Object.fromEntries(cfRes.headers.entries()));
        res.end(outBuf);
        return;
      }
      res.writeHead(405, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify({ error: "Method Not Allowed" }));
      return;
    }

    let relPath = decodeURIComponent(reqUrl.pathname);
    if (relPath === "/") relPath = "/index.html";
    const filePath = path.resolve(ROOT, "." + relPath);
    if (!filePath.startsWith(ROOT)) {
      res.writeHead(403);
      res.end("Forbidden");
      return;
    }
    try {
      const stat = await fs.stat(filePath);
      const target = stat.isDirectory() ? path.join(filePath, "index.html") : filePath;
      const data = await fs.readFile(target);
      const ext = path.extname(target).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      res.end(data);
    } catch {
      res.writeHead(404);
      res.end("Not Found");
    }
  });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const server = createDevServer();
  server.listen(PORT, "127.0.0.1", () => {
    console.log(`[dev-server] Serving ${ROOT} at http://127.0.0.1:${PORT}/game/index.html`);
  });
}
