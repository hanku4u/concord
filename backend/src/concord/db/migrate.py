"""The migration chain: apply, record, gate, and lint (`06` P25 to P30; D2 is Alembic, run as an explicit step).

- ``migrate`` runs under the migration credential, serialized by a PostgreSQL advisory lock (O4b, delegated). Each
  migration commits in its own transaction, so a failure leaves the database at the last successful migration
  (P28), reported as ``MigrationIncomplete``.
- Every applied revision is recorded once in ``concord_migration_log`` with the SHA-256 of its file (O4a,
  delegated). A shipped migration that is later edited no longer matches and makes the schema unservable.
- After every run the runtime role is granted data privileges only: it can read and write rows, and can neither
  change the schema nor alter the migration records (ADR 0020 O9c; P15).
- ``schema_status`` is what the serving process checks: an older or newer schema refuses to serve (ADR 0020 O4e).
- ``lint`` enforces expand-and-contract for destructive changes (ADR 0020 O4c; P30).
"""

from __future__ import annotations

import ast
import hashlib
import importlib.resources
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from packaging.version import Version
from sqlalchemy import Connection, text

LOCK_KEY = 0x636F6E636F7264  # "concord"
LOG_TABLE = "concord_migration_log"
VERSION_TABLE = "alembic_version"
APPEND_ONLY_TABLES = frozenset({"audit_records"})
UPDATE_ONLY_TABLES = frozenset({"ledger_anchor"})
READ_ONLY_TABLES = frozenset({"deployment_state"})


class MigrationIncomplete(Exception):
    """A migration failed. The database stays at ``recorded`` (None if nothing was applied)."""

    def __init__(self, failed: str, recorded: str | None) -> None:
        self.failed = failed
        self.recorded = recorded
        super().__init__(f"MigrationIncomplete: migration {failed} failed; recorded version is {recorded or 'none'}")


def _script_location() -> str:
    return str(importlib.resources.files("concord") / "migrations")


def alembic_config(connection: Connection | None = None) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", _script_location())
    if connection is not None:
        cfg.attributes["connection"] = connection
    return cfg


def script_directory() -> ScriptDirectory:
    return ScriptDirectory.from_config(alembic_config())


def head_revision() -> str:
    head = script_directory().get_current_head()
    assert head is not None, "the migration chain has a head"
    return head


def chain() -> list[str]:
    """Revisions from base to head."""
    return [rev.revision for rev in reversed(list(script_directory().walk_revisions()))]


def checksum(revision: str) -> str:
    path = Path(script_directory().get_revision(revision).path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def current_revision(connection: Connection) -> str | None:
    return MigrationContext.configure(connection).get_current_revision()


def _ensure_log(connection: Connection) -> None:
    connection.execute(
        text(
            f"CREATE TABLE IF NOT EXISTS {LOG_TABLE} ("
            " revision text PRIMARY KEY, checksum text NOT NULL,"
            " applied_at timestamptz NOT NULL DEFAULT now())"
        )
    )


def _record(connection: Connection, up_to: str | None) -> None:
    if up_to is None:
        return
    revisions = chain()
    for revision in revisions[: revisions.index(up_to) + 1]:
        connection.execute(
            text(f"INSERT INTO {LOG_TABLE} (revision, checksum) VALUES (:r, :c) ON CONFLICT (revision) DO NOTHING"),
            {"r": revision, "c": checksum(revision)},
        )


def _grant_runtime(connection: Connection, runtime_role: str) -> None:
    role = connection.dialect.identifier_preparer.quote(runtime_role)
    for statement in (
        f"GRANT USAGE ON SCHEMA public TO {role}",
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {role}",
        f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {role}",
        f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {VERSION_TABLE}, {LOG_TABLE} FROM {role}",
    ):
        connection.execute(text(statement))
    existing = set(connection.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).scalars())
    for table in APPEND_ONLY_TABLES & existing:
        # The application only appends audit records; retention pruning runs under the migration credential.
        connection.execute(text(f"REVOKE UPDATE, DELETE, TRUNCATE ON {table} FROM {role}"))
    for table in UPDATE_ONLY_TABLES & existing:
        # Single-row state the serving process updates but never creates or removes.
        connection.execute(text(f"REVOKE INSERT, DELETE, TRUNCATE ON {table} FROM {role}"))
    for table in READ_ONLY_TABLES & existing:
        # Only operator commands (migration credential) change these, e.g. the restore-in-progress flag.
        connection.execute(text(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {table} FROM {role}"))


def migrate(connection: Connection, runtime_role: str) -> str:
    """Apply pending migrations on a migration-role connection; return the recorded version."""
    connection.execute(text("SELECT pg_advisory_lock(:k)"), {"k": LOCK_KEY})
    connection.commit()
    try:
        _ensure_log(connection)
        connection.commit()
        try:
            command.upgrade(alembic_config(connection), "head")
        except Exception as exc:
            connection.rollback()
            recorded = current_revision(connection)
            revisions = chain()
            if recorded in revisions:
                position = revisions.index(recorded) + 1
                failed = revisions[position] if position < len(revisions) else "(after the head)"
            else:
                failed = revisions[0]
            try:
                _record(connection, recorded)
                _grant_runtime(connection, runtime_role)
                connection.commit()
            except Exception:  # noqa: BLE001 - keep MigrationIncomplete as the reported outcome
                connection.rollback()
            raise MigrationIncomplete(failed, recorded) from exc
        recorded = current_revision(connection)
        _record(connection, recorded)
        _grant_runtime(connection, runtime_role)
        connection.commit()
        assert recorded is not None
        return recorded
    finally:
        connection.rollback()
        connection.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_KEY})
        connection.commit()


Status = Literal["current", "behind", "ahead", "modified", "unrecorded", "uninitialized"]


@dataclass(frozen=True)
class SchemaStatus:
    status: Status
    recorded: str | None
    expected: str

    @property
    def servable(self) -> bool:
        return self.status == "current"


def schema_status(connection: Connection) -> SchemaStatus:
    """What the serving process checks before serving (ADR 0020 O4e; P29)."""
    expected = head_revision()
    recorded = current_revision(connection)
    if recorded is None:
        return SchemaStatus("uninitialized", None, expected)
    if recorded not in chain():
        return SchemaStatus("ahead", recorded, expected)
    if recorded != expected:
        return SchemaStatus("behind", recorded, expected)
    logged = dict(connection.execute(text(f"SELECT revision, checksum FROM {LOG_TABLE}")).all())
    if any(rev not in logged for rev in chain()):
        # A crash between a migration's commit and its record: re-running `concord migrate up` repairs it.
        return SchemaStatus("unrecorded", recorded, expected)
    if any(logged[rev] != checksum(rev) for rev in chain()):
        return SchemaStatus("modified", recorded, expected)
    return SchemaStatus("current", recorded, expected)


_DESTRUCTIVE = re.compile(
    # Alembic operations on any receiver (op.*, or a batch_alter_table context).
    r"\.(drop_table|drop_column|drop_constraint|drop_index|rename_table)\s*\("
    r"|\.alter_column\([^)]*\b(type_|new_column_name)\s*="
    # Raw SQL inside op.execute.
    r"|\bDROP\s+(TABLE|COLUMN|CONSTRAINT|INDEX|VIEW|SCHEMA|TYPE|SEQUENCE|FUNCTION)\b"
    r"|\bALTER\s+COLUMN\b[^;\n]*\bTYPE\b|\bRENAME\s+(TO|COLUMN)\b|\bTRUNCATE\b|\bDELETE\s+FROM\b",
    re.IGNORECASE,
)


def _module_constant(source: str, name: str) -> object:
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    return None


def lint(release: str, paths: list[Path] | None = None) -> list[str]:
    """Expand-and-contract check (ADR 0020 O4c; P30; T14).

    A migration with a destructive operation must either name the earlier release in which its expand step shipped
    (``EXPANDED_IN_RELEASE``, older than ``release``) or be marked irreversible with a release-note reference
    (``IRREVERSIBLE_RELEASE_NOTE``) that requires a pre-upgrade backup.
    """
    if paths is None:
        paths = [Path(rev.path) for rev in script_directory().walk_revisions()]
    problems: list[str] = []
    for path in sorted(paths):
        source = path.read_text(encoding="utf-8")
        upgrade = source.split("def downgrade", 1)[0]
        if not _DESTRUCTIVE.search(upgrade):
            continue
        expanded = _module_constant(source, "EXPANDED_IN_RELEASE")
        note = _module_constant(source, "IRREVERSIBLE_RELEASE_NOTE")
        if isinstance(expanded, str) and Version(expanded) < Version(release):
            continue
        if isinstance(note, str) and note.strip():
            continue
        problems.append(
            f"{path.name}: destructive change without expand-and-contract; set EXPANDED_IN_RELEASE to an earlier "
            "release, or IRREVERSIBLE_RELEASE_NOTE with the release-note reference"
        )
    return problems
