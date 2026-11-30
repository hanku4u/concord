"""Bundle the prebuilt frontend into the package (`06` P1 to P3, D3; ADR 0023).

From a checkout, the frontend is built first (``npm run build`` in the sibling ``frontend/``, which reads the
release version from ``src/concord/_version.py``) and its ``dist/`` is included: in the wheel as
``concord/frontend/``, and in the source distribution as ``frontend-dist/``. A wheel built from that source
distribution takes ``frontend-dist/`` instead, so it bundles the same files and needs no Node (D3: the source
distribution carries the prebuilt assets, never the frontend source). Editable installs bundle nothing: development
serves the frontend from Vite.
"""

import json
import shutil
import subprocess
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

_built: set[Path] = set()  # one frontend build per process, shared by the sdist and wheel targets


class FrontendBundleHook(BuildHookInterface):
    PLUGIN_NAME = "custom"

    def initialize(self, version: str, build_data: dict) -> None:
        if version == "editable":
            return
        root = Path(self.root)
        checkout = root.parent / "frontend"
        if (root / "PKG-INFO").is_file():  # an unpacked source distribution: its own prebuilt assets, never a sibling
            source = root / "frontend-dist"
            if not source.is_dir():
                raise RuntimeError("This source distribution carries no frontend-dist/ to bundle.")
        elif (checkout / "package.json").is_file():
            source = checkout / "dist"
            if checkout not in _built:
                npm = shutil.which("npm")
                if npm is None or not (checkout / "node_modules").is_dir():
                    raise RuntimeError("Building the package builds the frontend first (06 P1): install Node, then run "
                                       "`npm ci` in frontend/.")
                subprocess.run([npm, "run", "-s", "build"], cwd=checkout, check=True)
                _built.add(checkout)
        else:
            raise RuntimeError("No frontend to bundle: build from the repository checkout or its source distribution.")
        manifest = json.loads((source / "build-manifest.json").read_text(encoding="utf-8"))
        release = self.metadata.version
        if manifest.get("release") != release:
            raise RuntimeError(f"The frontend build records release {manifest.get('release')!r}, not {release!r}.")
        target = "concord/frontend" if self.target_name == "wheel" else "frontend-dist"
        build_data["force_include"][str(source)] = target
