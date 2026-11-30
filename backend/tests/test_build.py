"""`06` T1 and T54: the one package builds offline, bundles the prebuilt frontend, and contains nothing secret; the
bundled frontend exports for the proxy (ADR 0023).

The checkout's ``backend/`` and ``frontend/`` are copied side by side; the frontend copy reuses the installed
``node_modules`` as its pre-populated store. Hatchling builds from the project's own environment (no build isolation,
so no registry or cache is consulted), and its hook builds the frontend first. A wheel is then built again from the
source distribution, without the frontend checkout, to show D3: the same bundled files.
"""

import hashlib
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

FRONTEND_SOURCE = re.compile(
    r"\.(vue|ts|tsx|mts)$|(^|/)(package(-lock)?\.json|vite\.config\.[jt]s|tsconfig[^/]*\.json)$")


def _assert_no_secrets(name: str, data: bytes) -> None:
    for marker in SECRET_MARKERS:
        assert not marker.search(data), f"{name} contains a value matching {marker.pattern!r}"


def _copy(src: Path, dst: Path, ignore: tuple[str, ...]) -> Path:
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*ignore))
    return dst


def _bundled(wheel: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(wheel) as zf:
        return {n.removeprefix("concord/frontend/"): zf.read(n) for n in zf.namelist()
                if n.startswith("concord/frontend/") and not n.endswith("/")}


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path | bytes]:
    if shutil.which("npm") is None or not (FRONTEND / "node_modules").is_dir():
        pytest.skip("npm and installed frontend dependencies are required to build the package")
    root = tmp_path_factory.mktemp("checkout")
    backend = _copy(BACKEND, root / "backend", (".venv", "__pycache__", "dist", ".pytest_cache", "tests"))
    frontend = _copy(FRONTEND, root / "frontend", ("node_modules", "dist"))
    (frontend / "node_modules").symlink_to(FRONTEND / "node_modules", target_is_directory=True)
    out = root / "dist"
    log = subprocess.run([sys.executable, "-m", "hatchling", "build", "-d", str(out)],
                         cwd=backend, env=OFFLINE_ENV, capture_output=True, check=True)
    # D3: a wheel from the source distribution alone, with no frontend checkout beside it and no Node on the path.
    unpacked = tmp_path_factory.mktemp("sdist")
    with tarfile.open(next(out.glob("*.tar.gz"))) as tf:
        tf.extractall(unpacked, filter="data")
    from_sdist = root / "from-sdist"
    no_node = {**OFFLINE_ENV, "PATH": str(Path(sys.executable).parent)}
    log2 = subprocess.run([sys.executable, "-m", "hatchling", "build", "-t", "wheel", "-d", str(from_sdist)],
                          cwd=next(unpacked.iterdir()), env=no_node, capture_output=True, check=True)
    return {"wheel": next(out.glob("*.whl")), "sdist": next(out.glob("*.tar.gz")),
            "wheel_from_sdist": next(from_sdist.glob("*.whl")), "frontend": frontend,
            "log": log.stdout + log.stderr + log2.stdout + log2.stderr}


def test_the_package_builds_offline_with_the_bundled_frontend_and_nothing_else(built) -> None:
    _assert_no_secrets("build log", built["log"])
    wheel = built["wheel"]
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
    bundled = _bundled(wheel)
    assert "index.html" in bundled and any(n.startswith("assets/") for n in bundled)
    manifest = json.loads(bundled["build-manifest.json"])
    assert manifest["release"] == __version__ and manifest["extensions"] == []  # P5a: the one release version
    assert [n for n in bundled if FRONTEND_SOURCE.search(n)] == []  # no frontend source or build scaffold (P3)

    with tarfile.open(built["sdist"]) as tf:
        members = [m for m in tf.getmembers() if m.isfile()]
        for member in members:
            _assert_no_secrets(member.name, tf.extractfile(member).read())
        names = [m.name.split("/", 1)[1] for m in members]
    assert "frontend-dist/build-manifest.json" in names  # D3: the prebuilt assets
    allowed = {"src", "frontend-dist", "README.md", "pyproject.toml", "hatch_build.py", "PKG-INFO", ".gitignore"}
    assert {n.split("/", 1)[0] for n in names} <= allowed  # nothing else at the top level
    assert [n for n in names if n.startswith("frontend-dist/") and FRONTEND_SOURCE.search(n)] == []
    assert [n for n in names if n.startswith("src/") and not n.startswith("src/concord/")] == []

    # D3: a wheel built from the source distribution bundles the same files, byte for byte.
    digest = lambda files: {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}  # noqa: E731
    assert digest(_bundled(built["wheel_from_sdist"])) == digest(bundled)


def test_a_frontend_recording_another_release_is_not_bundled(built, tmp_path: Path) -> None:
    with tarfile.open(built["sdist"]) as tf:
        tf.extractall(tmp_path, filter="data")
    unpacked = next(tmp_path.iterdir())
    manifest = unpacked / "frontend-dist" / "build-manifest.json"
    manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "release": "0.0.0-other"}))
    refused = subprocess.run([sys.executable, "-m", "hatchling", "build", "-t", "wheel", "-d", str(tmp_path / "out")],
                             cwd=unpacked, env=OFFLINE_ENV, capture_output=True, text=True)
    assert refused.returncode != 0 and "0.0.0-other" in refused.stderr
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").glob("*.whl"))


def test_the_release_version_has_one_source() -> None:
    package = json.loads((FRONTEND / "package.json").read_text())
    assert package.get("private") is True  # never published to npm (ADR 0023; P5)
    assert package.get("version", __version__) == __version__  # a diverging copy fails T1 (P5a)


def _run_installed(site: Path, *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run the installed package's CLI with no configuration, no database, and no Node on the path (T54)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("CONCORD_")}
    env.update(PYTHONPATH=str(site), PATH=str(Path(sys.executable).parent))
    code = ("import sys, concord; assert concord.__file__.startswith(sys.argv.pop(1)); "
            "from concord.cli import main; main()")
    return subprocess.run([sys.executable, "-c", code, str(site), *args], cwd=cwd, env=env, capture_output=True,
                          text=True)


def test_the_bundled_frontend_exports_for_the_proxy(built, tmp_path: Path) -> None:
    site = tmp_path / "site"
    with zipfile.ZipFile(built["wheel"]) as zf:
        zf.extractall(site)
    bundled = _bundled(built["wheel"])

    def contents(directory: Path) -> dict[str, bytes]:
        return {str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob("*") if p.is_file()}

    target = tmp_path / "www"
    result = _run_installed(site, "frontend", "export", str(target), cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert contents(target) == bundled
    assert json.loads((target / "build-manifest.json").read_text())["release"] == __version__

    # Another release's files: refused with nothing changed, or replaced whole with --replace.
    shutil.rmtree(target)
    (target / "assets").mkdir(parents=True)
    (target / "assets" / "old-release.js").write_text("old")
    (target / "build-manifest.json").write_text('{"release": "0.0.1"}')
    before = contents(target)
    refused = _run_installed(site, "frontend", "export", str(target), cwd=tmp_path)
    assert refused.returncode == 1 and refused.stderr.startswith("ExportTargetNotEmpty:")
    assert contents(target) == before
    replaced = _run_installed(site, "frontend", "export", "--replace", str(target), cwd=tmp_path)
    assert replaced.returncode == 0, replaced.stderr
    assert contents(target) == bundled  # no file of the other release is left
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".www.")] == []  # no staging left behind

    # An existing empty directory is filled in place (a bind mount keeps working); files take the operator's umask,
    # never the installed modes (here made 0600, which a proxy running as another account could not read).
    for installed in (site / "concord" / "frontend").rglob("*"):
        if installed.is_file():
            installed.chmod(0o600)
    empty = tmp_path / "mounted"
    empty.mkdir()
    inode = empty.stat().st_ino
    assert _run_installed(site, "frontend", "export", str(empty), cwd=tmp_path).returncode == 0
    assert empty.stat().st_ino == inode and contents(empty) == bundled
    assert {p.stat().st_mode & 0o777 for p in empty.rglob("*") if p.is_file()} == {0o666 & ~_umask()}


def _umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


@pytest.mark.parametrize("case", ["file", "inside the package", "the package itself", "the package via a link"])
def test_export_refuses_a_target_that_is_not_a_separate_directory(built, tmp_path: Path, case: str) -> None:
    site = tmp_path / "site"
    with zipfile.ZipFile(built["wheel"]) as zf:
        zf.extractall(site)
    (tmp_path / "site-link").symlink_to(site, target_is_directory=True)  # e.g. /opt/concord -> /opt/concord-0.1.0
    target = {"file": tmp_path / "a-file", "inside the package": site / "concord" / "frontend" / "sub",
              "the package itself": site / "concord",
              "the package via a link": tmp_path / "site-link" / "concord"}[case]
    if case == "file":
        target.write_text("x")
    def snapshot() -> list[str]:  # the files, ignoring the bytecode caches the import itself writes
        return sorted(str(p) for p in tmp_path.rglob("*") if "__pycache__" not in p.parts)

    before = snapshot()
    refused = _run_installed(site, "frontend", "export", "--replace", str(target), cwd=tmp_path)
    assert refused.returncode == 1 and refused.stderr.startswith("ExportTargetInvalid:"), refused.stderr
    assert snapshot() == before


def test_export_needs_a_bundled_frontend(built, tmp_path: Path) -> None:
    site = tmp_path / "site"
    with zipfile.ZipFile(built["wheel"]) as zf:
        zf.extractall(site)
    shutil.rmtree(site / "concord" / "frontend")
    refused = _run_installed(site, "frontend", "export", str(tmp_path / "www"), cwd=tmp_path)
    assert refused.returncode == 1 and refused.stderr.startswith("FrontendNotBundled:")
    assert not (tmp_path / "www").exists()
