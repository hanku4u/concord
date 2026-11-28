"""`06` stage 3: database roles and the migration chain (T11 to T14, T25, T26, T53)."""

from __future__ import annotations

import logging
import shutil
import textwrap
from pathlib import Path

import pytest
import sqlalchemy
from fastapi.testclient import TestClient
from sqlalchemy import text

import postgres
from concord import __version__
from concord.app import create_app
from concord.config import ConfigurationError, LoadedConfig, load
from concord.db import migrate as mig
from concord.db.engine import make_engine

pytestmark = pytest.mark.db

PACKAGE_MIGRATIONS = Path(mig.__file__).resolve().parents[1] / "migrations"


def write_config(tmp_path: Path, server: postgres.PostgresServer, dbname: str) -> LoadedConfig:
    files = {}
    for role in (postgres.RUNTIME, postgres.MIGRATOR):
        files[role] = tmp_path / f"{role}.pw"
        files[role].write_text(server.passwords[role] + "\n")
    csrf = tmp_path / "csrf"
    csrf.write_text("x" * 64)
    path = tmp_path / "concord.toml"
    path.write_text(textwrap.dedent(f"""
        [http]
        origins = ["https://chat.example.test"]
        trusted_proxies = ["10.0.0.1"]

        [database]
        url = "{server.url(postgres.RUNTIME, dbname)}"
        password = {{ file = "{files[postgres.RUNTIME]}" }}
        migration_url = "{server.url(postgres.MIGRATOR, dbname)}"
        migration_password = {{ file = "{files[postgres.MIGRATOR]}" }}

        [secrets]
        csrf_secret = {{ file = "{csrf}" }}

        [ledger]
        variant = "file"
        path = "{tmp_path / 'ledger'}"
    """))
    return load(path)


def run_migrations(config: LoadedConfig) -> str:
    engine = make_engine(config.settings.database, "migration")
    try:
        with engine.connect() as connection:
            return mig.migrate(connection, postgres.RUNTIME)
    finally:
        engine.dispose()


@pytest.fixture
def config(tmp_path: Path, pg_server: postgres.PostgresServer, pg_database: str) -> LoadedConfig:
    return write_config(tmp_path, pg_server, pg_database)


@pytest.fixture
def scratch_chain(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A copy of the packaged chain that a test may extend; migrate and schema_status use it."""
    location = tmp_path / "migrations"
    shutil.copytree(PACKAGE_MIGRATIONS, location, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(mig, "_script_location", lambda: str(location))

    def add(revision: str, down: str, body: str) -> Path:
        path = location / "versions" / f"{revision}_test.py"
        lines = [
            "from alembic import op",
            f'revision = "{revision}"',
            f'down_revision = "{down}"',
            "branch_labels = None",
            "depends_on = None",
            "def upgrade():",
            textwrap.indent(textwrap.dedent(body), "    "),
            "def downgrade():",
            "    raise NotImplementedError",
        ]
        path.write_text("\n".join(lines) + "\n")
        return path

    return add


def records(config: LoadedConfig) -> list[tuple[str, str]]:
    engine = make_engine(config.settings.database, "migration")
    try:
        with engine.connect() as connection:
            return [tuple(r) for r in connection.execute(
                text(f"SELECT revision, checksum FROM {mig.LOG_TABLE} ORDER BY revision")).all()]
    finally:
        engine.dispose()


# T11 — the chain applies once, in order, and records its version.
def test_t11_chain_applies_once_and_records_its_version(config: LoadedConfig, scratch_chain) -> None:
    scratch_chain("0002", "0001", 'op.execute("CREATE TABLE widgets (id int primary key)")')
    assert run_migrations(config) == "0002"
    first = records(config)
    assert [rev for rev, _ in first] == ["0001", "0002"]
    assert all(checksum == mig.checksum(rev) for rev, checksum in first)
    assert run_migrations(config) == "0002"  # nothing runs twice
    assert records(config) == first


# T12 — a failed migration does not advance the recorded version, names itself, and blocks serving.
def test_t12_failed_migration_stops_at_the_last_success(config: LoadedConfig, scratch_chain) -> None:
    scratch_chain("0002", "0001", 'op.execute("CREATE TABLE widgets (id int primary key)")')
    scratch_chain("0003", "0002", 'op.execute("CREATE TABLE gadgets (id int)")\nop.execute("SELECT 1/0")')
    with pytest.raises(mig.MigrationIncomplete) as info:
        run_migrations(config)
    assert (info.value.failed, info.value.recorded) == ("0003", "0002")
    assert [rev for rev, _ in records(config)] == ["0001", "0002"]
    engine = make_engine(config.settings.database, "runtime")
    with engine.connect() as connection:
        assert mig.schema_status(connection).status == "behind"
        tables = connection.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public'")).scalars().all()
    engine.dispose()
    assert "widgets" in tables and "gadgets" not in tables  # 0003 rolled back as a whole


# T13 — the backend refuses an older or newer schema, with no stack trace or database error string.
@pytest.mark.parametrize("case", ["behind", "ahead", "uninitialized", "modified"])
def test_t13_backend_refuses_an_unservable_schema(config: LoadedConfig, scratch_chain, case: str) -> None:
    if case != "uninitialized":
        run_migrations(config)
    if case == "behind":
        scratch_chain("0002", "0001", "pass")
    elif case == "ahead":
        engine = make_engine(config.settings.database, "migration")
        with engine.begin() as connection:
            connection.execute(text("UPDATE alembic_version SET version_num = '9999'"))
        engine.dispose()
    elif case == "modified":
        path = Path(mig._script_location()) / "versions" / "0001_baseline.py"
        path.write_text(path.read_text() + "\n# edited after shipping\n")
    with TestClient(create_app(config)) as client:
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 503
        body = response.json()
        assert body["category"] == "unavailable" and body["domain_error"] == "SchemaVersionMismatch"
        assert "Traceback" not in response.text and "psycopg" not in response.text
        assert client.get("/api/v1/health/live").json() == {"status": "ok"}


def test_t13_current_schema_is_servable(config: LoadedConfig) -> None:
    run_migrations(config)
    with TestClient(create_app(config)) as client:
        assert client.get("/api/v1/health/ready").json() == {"status": "ok"}


# T14 — a destructive change follows expand-and-contract.
def test_t14_destructive_change_requires_expand_contract_or_release_note(tmp_path: Path) -> None:
    def migration(name: str, extra: str) -> Path:
        path = tmp_path / name
        path.write_text(f'revision = "x"\n{extra}\ndef upgrade():\n    op.drop_column("users", "nickname")\n')
        return path

    bare = migration("a.py", "")
    same_release = migration("b.py", f'EXPANDED_IN_RELEASE = "{__version__}"')
    expanded = migration("c.py", 'EXPANDED_IN_RELEASE = "0.0.1"')
    noted = migration("d.py", 'IRREVERSIBLE_RELEASE_NOTE = "release notes 0.1.0: back up before upgrading"')
    problems = mig.lint(__version__, [bare, same_release, expanded, noted])
    assert [p.split(":")[0] for p in problems] == ["a.py", "b.py"]
    assert mig.lint(__version__) == []  # the shipped chain passes


# T25 — rotating a database password is a restart that exposes no old value and runs no migration.
def test_t25_password_rotation_is_a_restart(config: LoadedConfig, pg_server: postgres.PostgresServer,
                                            caplog: pytest.LogCaptureFixture) -> None:
    run_migrations(config)
    old = pg_server.passwords[postgres.RUNTIME]
    new = old + "-rotated"
    pg_server.set_password(postgres.RUNTIME, new)
    config.settings.database.password.file.write_text(new + "\n")
    caplog.set_level(logging.DEBUG)
    with TestClient(create_app(config)) as client:  # "restart": a new process reads the file again
        assert client.get("/api/v1/health/ready").json() == {"status": "ok"}
    assert [rev for rev, _ in records(config)] == ["0001"]
    assert old not in caplog.text and new not in caplog.text


# T26 — the runtime role cannot alter the schema or the migration records; the migration role can.
def test_t26_runtime_role_cannot_alter_the_schema(config: LoadedConfig) -> None:
    run_migrations(config)
    runtime = make_engine(config.settings.database, "runtime")
    for statement in ("CREATE TABLE intruder (id int)", "UPDATE alembic_version SET version_num = '0000'",
                      f"DELETE FROM {mig.LOG_TABLE}", "DROP TABLE alembic_version"):
        with runtime.connect() as connection, pytest.raises(sqlalchemy.exc.ProgrammingError):
            connection.execute(text(statement))
    runtime.dispose()
    migration = make_engine(config.settings.database, "migration")
    with migration.begin() as connection:
        connection.execute(text("CREATE TABLE allowed (id int)"))
    migration.dispose()


# T53 — the started backend's database session runs as the runtime role, and never with the migration credential.
def test_t53_backend_serves_as_the_runtime_role(config: LoadedConfig) -> None:
    run_migrations(config)
    app = create_app(config)
    with TestClient(app):
        assert app.state.database_role == postgres.RUNTIME


def test_t53_same_role_for_runtime_and_migration_is_refused(tmp_path: Path, config: LoadedConfig) -> None:
    text_ = config.source.read_text()
    runtime_user = f"{postgres.RUNTIME}@"
    path = tmp_path / "same.toml"
    path.write_text(text_.replace(f"{postgres.MIGRATOR}@", runtime_user))
    with pytest.raises(ConfigurationError) as info:
        load(path)
    assert any("must use different roles" in p for p in info.value.problems)


@pytest.mark.parametrize("body", [
    'with op.batch_alter_table("t") as b:\n    b.drop_column("c")',
    'op.execute("ALTER TABLE t ALTER COLUMN c TYPE bigint")',
    'op.execute("TRUNCATE t")',
    'op.execute("DROP INDEX ix_t")',
    'op.execute("DROP VIEW v")',
    'op.execute("DELETE FROM t")',
    'op.alter_column("t", "c", new_column_name="d")',
])
def test_t14_lint_catches_batch_and_raw_sql_forms(tmp_path: Path, body: str) -> None:
    path = tmp_path / "m.py"
    path.write_text(f"def upgrade():\n{textwrap.indent(body, '    ')}\n")
    assert mig.lint(__version__, [path])


def test_missing_record_is_reported_as_unrecorded(config: LoadedConfig) -> None:
    run_migrations(config)
    engine = make_engine(config.settings.database, "migration")
    with engine.begin() as connection:
        connection.execute(text(f"DELETE FROM {mig.LOG_TABLE}"))
    with engine.connect() as connection:
        assert mig.schema_status(connection).status == "unrecorded"
    engine.dispose()
    run_migrations(config)  # re-running repairs the record
    assert [rev for rev, _ in records(config)] == ["0001"]


def test_unreachable_database_refuses_startup(config: LoadedConfig, tmp_path: Path) -> None:
    from concord.app import DatabaseUnavailable

    text_ = config.source.read_text()
    port = text_.split("127.0.0.1:")[1].split("/")[0]
    path = tmp_path / "down.toml"
    path.write_text(text_.replace(f"127.0.0.1:{port}", "127.0.0.1:1"))
    with pytest.raises(DatabaseUnavailable):
        with TestClient(create_app(load(path))):
            pass
