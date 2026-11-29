"""Run the full backend test suite, skipping it when this exact tree already passed.

Usage, from ``backend/``: ``uv run python scripts/full_suite.py [--force]``.

The fingerprint covers the content of every tracked and untracked, non-ignored file in the repository (so the lock
files, but not an installed ``node_modules`` that drifted from its lock), the Python interpreter, the ``postgres:17``
image's identifier, and the presence of ``docker``, ``node``, ``npm``, and ``frontend/node_modules``, each of which
decides whether a group of tests runs or is skipped. A pass is recorded only when the fingerprint is the same after
the run as before, so an edit left in place during the run is caught (one made and reverted within it is not). A
failed run records nothing, and an unreadable record counts as none. The record is kept in the git directory,
outside the tree. ``--force`` runs the suite regardless.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
ROOT = BACKEND.parent


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def fingerprint() -> str:
    digest = hashlib.sha256()
    for name in sorted(_git("ls-files", "-z", "-co", "--exclude-standard").split(b"\0")):
        if not name:
            continue
        path = ROOT / name.decode()
        if not path.is_file():  # deleted but still in the index
            continue
        digest.update(name + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    digest.update(json.dumps(environment(), sort_keys=True).encode())
    return digest.hexdigest()


def environment() -> dict[str, object]:
    """What decides which tests run, mirroring the skip checks in ``tests/postgres.py``, ``tests/conftest.py``, and
    ``tests/test_build.py``."""
    image = None
    if shutil.which("docker"):
        inspect = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", "postgres:17"],
                                 capture_output=True, text=True, check=False)
        image = inspect.stdout.strip() if inspect.returncode == 0 else None
    return {"python": sys.version, "docker": shutil.which("docker") is not None, "postgres_image": image,
            "node": shutil.which("node") is not None, "npm": shutil.which("npm") is not None,
            "node_modules": (ROOT / "frontend" / "node_modules").is_dir()}


def stamp_path() -> Path:
    return ROOT / _git("rev-parse", "--git-path", "concord-full-suite.json").decode().strip()


def _read(stamp: Path) -> dict:
    try:
        last = json.loads(stamp.read_text())
    except (OSError, ValueError):
        return {}
    return last if isinstance(last, dict) else {}


def main(argv: list[str]) -> int:
    force = "--force" in argv
    before = fingerprint()
    stamp = stamp_path()
    last = _read(stamp)
    if not force and last.get("fingerprint") == before:
        print(f"full suite skipped: this exact tree passed at {last.get('at')} ({last.get('summary')}); "
              "--force to run it anyway")
        return 0
    lines: list[str] = []
    with subprocess.Popen(["uv", "run", "pytest", "-q"], cwd=BACKEND, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True) as run:
        for line in run.stdout:  # type: ignore[union-attr]
            sys.stdout.write(line)
            lines.append(line)
    summary = next((line.strip().strip("= ") for line in reversed(lines) if line.strip()), "")
    if run.returncode != 0:
        return run.returncode
    if fingerprint() != before:
        print("full suite passed, but the tree changed during the run; not recorded")
        return 0
    stamp.write_text(json.dumps({"fingerprint": before, "summary": summary,
                                 "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
