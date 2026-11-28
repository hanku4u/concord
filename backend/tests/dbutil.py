"""Shared database test helpers: a configuration for the test container, and migration."""

from __future__ import annotations

import textwrap
from pathlib import Path

import postgres
from concord.config import LoadedConfig, load
from concord.db import migrate as mig
from concord.db.engine import make_engine


def write_config(tmp_path: Path, server: postgres.PostgresServer, dbname: str) -> LoadedConfig:
    files = {}
    for role in (postgres.RUNTIME, postgres.MIGRATOR):
        files[role] = tmp_path / f"{role}.pw"
        files[role].write_text(server.passwords[role] + "\n")
    (tmp_path / "ledger").mkdir(exist_ok=True)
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


