from pathlib import Path
import shutil

import pytest

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
FRONTEND = REPO / "frontend"


@pytest.fixture
def node() -> str:
    path = shutil.which("node")
    if path is None:
        pytest.skip("node is required for the generated-TypeScript tests")
    if not (FRONTEND / "node_modules").is_dir():
        pytest.skip("frontend dependencies are not installed (run `npm ci` in frontend/)")
    return path
