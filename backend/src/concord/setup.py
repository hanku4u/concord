"""``concord setup``: the instance identity and the bootstrap administrator (`02` P28 to P32; ADR 0020 A10a to A10c,
Q1a; ADR 0021 genesis anchor).

Setup is one database transaction that creates the instance row (whose existence is "setup complete"), the
administrator account, its password credential, and its audit record, and commits through the ledger writer with the
genesis entry, so the first backup already carries an anchor. An interrupted run leaves nothing in the database; the
next run cancels the genesis entry it left pending and starts again. Every input is validated, and the password
hashed, before any entry is appended for this setup. It runs under the migration credential (`06` P15).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import sqlalchemy.exc
from pydantic_core import PydanticCustomError
from sqlalchemy import Engine, text

from concord import inputs
from concord.audit import AuditAction, AuditEvent, TargetType, record
from concord.clock import Clock
from concord.errors import OperatorRefusal
from concord.ids import new_id
from concord.db.migrate import schema_status
from concord.ledger.startup import Mode, check
from concord.ledger.writer import LedgerWriter
from concord.passwords import PasswordHashing

log = logging.getLogger("concord.setup")

_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_IDENTITY = re.compile(rf"{_LABEL}(?:\.{_LABEL})*")


def instance_identity(value: str) -> str:
    """A lowercase DNS name (Q1a). Not folded: an uppercase, schemed, or underscored value is refused."""
    if len(value) > 253 or not _IDENTITY.fullmatch(value):
        raise OperatorRefusal("InstanceIdentityInvalid")
    return value


@dataclass(frozen=True)
class SetupResult:
    account_id: str
    username: str
    identity: str
    cancelled_interrupted: bool


def _validated(fn, value: str) -> str:  # noqa: ANN001
    try:
        return fn(value)
    except PydanticCustomError as exc:
        raise OperatorRefusal(exc.type) from None


def is_complete(engine: Engine) -> bool:
    with engine.connect() as connection:
        return connection.execute(text("SELECT count(*) FROM instance")).scalar_one() > 0


def precheck(*, username: str, identity: str) -> None:
    instance_identity(identity)
    _validated(inputs.username, username)


def run_setup(engine: Engine, writer: LedgerWriter, ledger_dir: Path, hashing: PasswordHashing, clock: Clock, *,
              username: str, identity: str, password: str) -> SetupResult:
    identity = instance_identity(identity)
    username = _validated(inputs.username, username)
    password = _validated(inputs.new_password, password)
    with engine.connect() as connection:
        if not schema_status(connection).servable:
            raise OperatorRefusal("SchemaVersionMismatch")
        connection.rollback()
        if is_complete(engine):
            raise OperatorRefusal("SetupAlreadyCompleted")
        # The same ledger check every start runs: a database that lost its history needs `concord restore`, not a
        # fresh setup over it (P55).
        if check(writer, connection, ledger_dir).mode == Mode.RESTORE_REQUIRED:
            raise OperatorRefusal("RestoreRequired")
    digest = hashing.hash(password)

    with engine.connect() as connection:
        cancelled = writer.cancel_interrupted_setup(connection)
        now = clock.now()
        account_id = new_id()
        try:
            connection.execute(text("INSERT INTO instance (id, identity, setup_completed_at) VALUES (1, :i, :at)"),
                               {"i": identity, "at": now})
        except sqlalchemy.exc.IntegrityError:
            connection.rollback()
            raise OperatorRefusal("SetupAlreadyCompleted") from None  # a concurrent run won
        connection.execute(text(
            "INSERT INTO accounts (id, instance, username, display_name, instance_administrator, created_at)"
            " VALUES (:id, :i, :u, NULL, true, :at)"), {"id": account_id, "i": identity, "u": username, "at": now})
        connection.execute(text(
            "INSERT INTO credentials (account_id, kind, hash, created_at) VALUES (:id, 'password', :h, :at)"),
            {"id": account_id, "h": digest, "at": now})
        record(connection, AuditEvent(AuditAction.INSTANCE_ADMINISTRATOR_GRANT, TargetType.ACCOUNT, account_id,
                                      actor_id=None), clock)
        writer.write(connection, None, genesis=True)  # anchors, appends, commits, and marks the genesis entry
    log.info("setup completed: instance %s, instance administrator %s (account %s) granted by the operator",
             identity, username, account_id)
    return SetupResult(account_id, username, identity, cancelled)
