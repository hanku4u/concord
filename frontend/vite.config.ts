import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import { buildManifest } from "./build/build-manifest.ts";

const root = fileURLToPath(new URL(".", import.meta.url));

export default defineConfig({
  plugins: [vue(), buildManifest(root)],
  build: {
    // Emit every asset as a file. The mandated CSP's default-src 'self' blocks data: URIs, so fonts and images must
    // never be inlined (ADR 0020 O3e; `06` P20a).
    assetsInlineLimit: 0,
  },
});
