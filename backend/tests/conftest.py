from collections.abc import Iterator
from pathlib import Path
import shutil

import pytest

import postgres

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


@pytest.fixture(scope="session")
def pg_server() -> Iterator[postgres.PostgresServer]:
    if not postgres.docker_available():
        pytest.skip(f"Docker with the {postgres.IMAGE} image is required for database tests")
    server = postgres.start()
    try:
        yield server
    finally:
        postgres.stop(server)


@pytest.fixture
def pg_database(pg_server: postgres.PostgresServer) -> str:
    return pg_server.new_database()


@pytest.fixture
def migrated(tmp_path: Path, pg_server: postgres.PostgresServer, pg_database: str):
    """A fully migrated database and its configuration."""
    from dbutil import run_migrations, write_config

    config = write_config(tmp_path, pg_server, pg_database)
    run_migrations(config)
    return config
