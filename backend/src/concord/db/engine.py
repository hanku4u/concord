"""Engines for the two database roles (ADR 0020 O9c; `06` P15).

The serving process uses only the runtime credential (``database.url`` and ``database.password``). The migration
credential (``database.migration_url`` and ``database.migration_password``) is read only by operator commands.
Passwords come from the secret channel and are never logged: SQLAlchemy hides them in URL renderings.
"""

from __future__ import annotations

from typing import Literal

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url

from concord.config import DatabaseConfig

Role = Literal["runtime", "migration"]


class MigrationCredentialMissing(Exception):
    """An operator command needs ``database.migration_url``."""


def database_url(db: DatabaseConfig, role: Role) -> URL:
    if role == "migration":
        if db.migration_url is None:
            raise MigrationCredentialMissing("database.migration_url is required for this command")
        raw, secret = db.migration_url, db.migration_password
    else:
        raw, secret = db.url, db.password
    url = make_url(raw).set(drivername="postgresql+psycopg")
    if secret is not None:
        url = url.set(password=secret.read())
    return url


def make_engine(db: DatabaseConfig, role: Role) -> Engine:
    return create_engine(
        database_url(db, role),
        pool_size=db.pool_size if role == "runtime" else 1,
        pool_pre_ping=True,
        hide_parameters=True,
    )
