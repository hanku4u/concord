import { fileURLToPath } from "node:url";
import { defineConfig, type ProxyOptions } from "vite";
import vue from "@vitejs/plugin-vue";
import { buildManifest } from "./build/build-manifest.ts";

const root = fileURLToPath(new URL(".", import.meta.url));

// Development only (`10` "Local development"): forward `/api` HTTP and the WebSocket upgrade to a local backend,
// leaving `Origin` unchanged like the production proxy (`06` P20 item 2). The target is overridable (H5).
const backend = process.env.CONCORD_DEV_BACKEND ?? "http://127.0.0.1:8000";
const proxy: Record<string, ProxyOptions> = { "/api": { target: backend, ws: true, changeOrigin: false } };

// The ADR 0020 O3e CSP (`06` P20a), with the preview's own `ws:` origin in place of the deployed `wss:` one, so a
// build is checked under the real policy (`10` T28). The dev server applies none: its client injects styles.
const PREVIEW_PORT = 4173;
const csp = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' data:",
  `connect-src 'self' ws://localhost:${PREVIEW_PORT}`,
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

export default defineConfig({
  plugins: [vue(), buildManifest(root)],
  build: {
    // Emit every asset as a file. The mandated CSP's default-src 'self' blocks data: URIs for everything but images,
    // so fonts and other assets must never be inlined (ADR 0020 O3e; `06` P20a).
    assetsInlineLimit: 0,
  },
  server: { host: "localhost", port: 5173, strictPort: true, proxy },
  preview: {
    host: "localhost",
    port: PREVIEW_PORT,
    strictPort: true,
    proxy,
    headers: { "Content-Security-Policy": csp },
  },
});
