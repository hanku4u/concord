"""`06` T2 and T3: the schema artifact and generated TypeScript are deterministic, committed, and checked."""

import copy
import json
import os
import subprocess
from pathlib import Path

from click.testing import CliRunner

from concord.cli import main
from concord.schema import build_schema, render_schema

from conftest import BACKEND, FRONTEND

SCHEMA = BACKEND / "src" / "concord" / "openapi.json"
TYPES = FRONTEND / "src" / "api" / "schema.d.ts"
GENERATOR = FRONTEND / "scripts" / "generate-api.mjs"


def test_schema_rendering_is_deterministic() -> None:
    assert render_schema(build_schema()) == render_schema(build_schema())


def test_committed_schema_matches_the_application() -> None:
    result = CliRunner().invoke(main, ["schema", "export", "--check", str(SCHEMA)])
    assert result.exit_code == 0, result.output


def test_schema_check_fails_and_names_the_file_on_drift(tmp_path: Path) -> None:
    stale = tmp_path / "openapi.json"
    schema = json.loads(SCHEMA.read_text())
    schema["paths"].pop("/api/v1/health/ready")
    stale.write_text(render_schema(schema))
    result = CliRunner().invoke(main, ["schema", "export", "--check", str(stale)])
    assert result.exit_code == 1
    assert str(stale) in result.output


def _generate(node: str, schema: Path, out: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CONCORD_SCHEMA": str(schema), "CONCORD_TYPES_OUT": str(out)}
    return subprocess.run(
        [node, str(GENERATOR), *extra], cwd=FRONTEND, env=env, capture_output=True, text=True, check=False
    )


def test_generated_types_are_deterministic_and_committed(node: str, tmp_path: Path) -> None:
    first, second = tmp_path / "a.d.ts", tmp_path / "b.d.ts"
    assert _generate(node, SCHEMA, first).returncode == 0
    assert _generate(node, SCHEMA, second).returncode == 0
    assert first.read_text() == second.read_text() == TYPES.read_text()


def test_changed_schema_changes_types_and_check_names_the_drift(node: str, tmp_path: Path) -> None:
    changed = json.loads(SCHEMA.read_text())
    extra = copy.deepcopy(changed["paths"]["/api/v1/health/live"])
    extra["get"]["operationId"] = "getExtra"
    changed["paths"]["/api/v1/health/extra"] = extra
    changed_path = tmp_path / "openapi.json"
    changed_path.write_text(render_schema(changed))

    out = tmp_path / "schema.d.ts"
    assert _generate(node, changed_path, out).returncode == 0
    assert out.read_text() != TYPES.read_text()

    committed_copy = tmp_path / "committed.d.ts"
    committed_copy.write_text(TYPES.read_text())
    check = _generate(node, changed_path, committed_copy, "--check")
    assert check.returncode == 1
    assert "committed.d.ts" in check.stderr
