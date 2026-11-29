// @vitest-environment node
// `10` T33: the Vite dev proxy forwards a sign-in and a WebSocket handshake with `Origin` unchanged. Loopback only.
import { once } from "node:events";
import http from "node:http";
import type { AddressInfo } from "node:net";

import { createServer, type ViteDevServer } from "vite";
import { afterAll, beforeAll, expect, it } from "vitest";

const seen: { kind: string; path?: string; origin?: string }[] = [];
let backend: http.Server;
let vite: ViteDevServer;
let vitePort: number;

beforeAll(async () => {
  backend = http.createServer((request, response) => {
    seen.push({ kind: "http", path: request.url, origin: request.headers.origin });
    response.writeHead(201, { "Content-Type": "application/json" }).end("{}");
  });
  backend.on("upgrade", (request, socket) => {
    seen.push({ kind: "upgrade", path: request.url, origin: request.headers.origin });
    socket.end("HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n");
  });
  backend.listen(0, "127.0.0.1");
  await once(backend, "listening");
  process.env.CONCORD_DEV_BACKEND = `http://127.0.0.1:${(backend.address() as AddressInfo).port}`;
  vite = await createServer({ configFile: "vite.config.ts", server: { port: 0, strictPort: false }, logLevel: "silent" });
  await vite.listen();
  vitePort = (vite.httpServer!.address() as AddressInfo).port;
});

afterAll(async () => {
  await vite?.close();
  backend?.close();
  delete process.env.CONCORD_DEV_BACKEND;
});

function send(options: http.RequestOptions, body?: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const request = http.request({ host: "localhost", port: vitePort, ...options }, (response) => {
      response.resume();
      response.on("end", resolve);
    });
    request.on("upgrade", (_response, socket) => {
      socket.destroy();
      resolve();
    });
    request.on("error", reject);
    request.end(body);
  });
}

it("forwards a sign-in with the browser's Origin", async () => {
  await send({ method: "POST", path: "/api/v1/sessions", headers: { Origin: "http://localhost:5173",
    "Content-Type": "application/json" } }, JSON.stringify({ username: "alice", password: "a long passphrase" }));
  expect(seen).toContainEqual({ kind: "http", path: "/api/v1/sessions", origin: "http://localhost:5173" });
});

it("forwards the WebSocket handshake with the browser's Origin", async () => {
  const before = seen.length;
  await send({ path: "/api/v1/events", headers: { Origin: "http://localhost:5173", Connection: "Upgrade",
    Upgrade: "websocket", "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ==" } })
    .catch(() => undefined); // the stub refuses the upgrade; only what reached it matters
  await new Promise<void>((resolve) => setImmediate(resolve));
  expect(seen.slice(before)).toContainEqual({ kind: "upgrade", path: "/api/v1/events", origin: "http://localhost:5173" });
});
