// Build-manifest plugin (ADR 0020 E5a; `06` P6, `07` P12).
//
// Writes dist/build-manifest.json recording the release version (from backend/src/concord/_version.py), the host's
// extension interface version, and every extension in the build list (concord.extensions.json). Spec 07 stage 2 adds
// extension composition and the interface checks; this plugin only records what was built.
import fs from "node:fs";
import path from "node:path";
import type { Plugin } from "vite";

export const HOST_INTERFACE_VERSION = "1.0";

interface BuildList {
  extensions: string[];
}

/** The release version, read from its single source in the backend package (`06` P5a; ADR 0023). */
export function releaseVersion(root: string): string {
  const source = fs.readFileSync(path.join(root, "..", "backend", "src", "concord", "_version.py"), "utf8");
  const match = /^__version__\s*=\s*"([^"]+)"\s*$/m.exec(source);
  if (!match) throw new Error("backend/src/concord/_version.py does not define __version__");
  return match[1];
}

export function buildManifest(root: string): Plugin {
  return {
    name: "concord-build-manifest",
    apply: "build",
    generateBundle() {
      const list: BuildList = JSON.parse(fs.readFileSync(path.join(root, "concord.extensions.json"), "utf8"));
      const manifest = {
        release: releaseVersion(root),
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
