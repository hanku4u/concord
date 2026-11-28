"""`06` T1: both packages build offline and carry what they must, and nothing secret.

The backend builds with hatchling from the project's own environment (no build isolation, so no registry or
cache is consulted). The frontend builds from a copy that reuses the installed ``node_modules`` as its
pre-populated store and is packed with ``npm pack --dry-run``, which never publishes.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from concord import __version__

from conftest import BACKEND, FRONTEND

pytestmark = pytest.mark.build

# A fixture that needs a credential uses a value containing this marker (`06` P7); none may reach an artifact.
SECRET_MARKERS = [re.compile(rb"concord-test-secret"), re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")]

OFFLINE_ENV = {
    **os.environ,
    "PIP_NO_INDEX": "1",
    "UV_OFFLINE": "1",
    "npm_config_offline": "true",
    "npm_config_audit": "false",
    "npm_config_fund": "false",
    "npm_config_update_notifier": "false",
}


def _assert_no_secrets(name: str, data: bytes) -> None:
    for marker in SECRET_MARKERS:
        assert not marker.search(data), f"{name} contains a value matching {marker.pattern!r}"


def _copy(src: Path, dst: Path, ignore: tuple[str, ...]) -> Path:
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*ignore))
    return dst


def test_backend_package_builds_offline_with_required_contents(tmp_path: Path) -> None:
    src = _copy(BACKEND, tmp_path / "backend", (".venv", "__pycache__", "dist", ".pytest_cache", "tests"))
    out = tmp_path / "dist"
    log = subprocess.run(
        [sys.executable, "-m", "hatchling", "build", "-d", str(out)],
        cwd=src, env=OFFLINE_ENV, capture_output=True, check=True,
    )
    _assert_no_secrets("backend build log", log.stdout + log.stderr)

    wheel = next(out.glob("*.whl"))
    assert __version__ in wheel.name
    with zipfile.ZipFile(wheel) as zf:
        names = set(zf.namelist())
        assert "concord/app.py" in names
        assert "concord/openapi.json" in names
        assert "concord/migrations/env.py" in names
        assert "concord/migrations/script.py.mako" in names
        assert "concord/migrations/versions/0001_baseline.py" in names
        entry_points = next(n for n in names if n.endswith("entry_points.txt"))
        assert "concord = concord.cli:main" in zf.read(entry_points).decode()
        assert not any(n.startswith("tests/") for n in names)
        for n in names:
            _assert_no_secrets(n, zf.read(n))

    sdist = next(out.glob("*.tar.gz"))
    with tarfile.open(sdist) as tf:
        for member in tf.getmembers():
            if member.isfile():
                _assert_no_secrets(member.name, tf.extractfile(member).read())


def test_frontend_package_builds_offline_with_assets_and_source(tmp_path: Path) -> None:
    npm = shutil.which("npm")
    if npm is None or not (FRONTEND / "node_modules").is_dir():
        pytest.skip("npm and installed frontend dependencies are required")
    src = _copy(FRONTEND, tmp_path / "frontend", ("node_modules", "dist"))
    (src / "node_modules").symlink_to(FRONTEND / "node_modules", target_is_directory=True)

    build = subprocess.run([npm, "run", "-s", "build"], cwd=src, env=OFFLINE_ENV, capture_output=True, check=True)
    _assert_no_secrets("frontend build log", build.stdout + build.stderr)

    pack = subprocess.run(
        [npm, "pack", "--dry-run", "--json"], cwd=src, env=OFFLINE_ENV, capture_output=True, check=True
    )
    packed = json.loads(pack.stdout)
    # npm 11+ keys the report by package name; older npm returns a list.
    info = packed["@concord-chat/web"] if isinstance(packed, dict) else packed[0]
    files = {f["path"] for f in info["files"]}
    assert info["version"] == __version__, "both packages carry the same release version (ADR 0020 O1b)"
    assert "dist/index.html" in files
    assert "dist/build-manifest.json" in files
    manifest = json.loads((src / "dist" / "build-manifest.json").read_text())
    assert manifest["release"] == __version__ and manifest["extensions"] == []
    assert any(f.startswith("dist/assets/") for f in files)
    assert "src/main.ts" in files and "src/api/schema.d.ts" in files
    assert "vite.config.ts" in files
    for f in files:
        _assert_no_secrets(f, (src / f).read_bytes())
