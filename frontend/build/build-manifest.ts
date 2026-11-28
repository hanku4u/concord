// Build-manifest plugin (ADR 0020 E5a; `06` P6, `07` P12).
//
// Writes dist/build-manifest.json recording the release version, the host's extension interface version, and every
// extension in the build list (concord.extensions.json). Spec 07 stage 2 adds extension composition and the
// interface checks; this plugin only records what was built.
import fs from "node:fs";
import path from "node:path";
import type { Plugin } from "vite";

export const HOST_INTERFACE_VERSION = "1.0";

interface BuildList {
  extensions: string[];
}

export function buildManifest(root: string): Plugin {
  return {
    name: "concord-build-manifest",
    apply: "build",
    generateBundle() {
      const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));
      const list: BuildList = JSON.parse(fs.readFileSync(path.join(root, "concord.extensions.json"), "utf8"));
      const manifest = {
        release: pkg.version,
        interfaceVersion: HOST_INTERFACE_VERSION,
        extensions: list.extensions,
      };
      this.emitFile({
        type: "asset",
        fileName: "build-manifest.json",
        source: JSON.stringify(manifest, null, 2) + "\n",
      });
    },
  };
}
