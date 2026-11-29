"""``concord admin grant`` and ``revoke``: instance-administrator authority by operator command only (ADM-8, ADM-9,
MSG-13; ADR 0020 A10d, A10e, O9h; `02` P49).

A successful run changes the flag, writes an audit record with "operator" as actor, and commits through the ledger
writer with one entry (account and time), in one transaction. A repeated grant, a revoke from an account without
the authority, a refused revoke, and an unknown username change nothing and write neither. Authority is read from
the database on every check, so it takes effect without a new sign-in, and a revoke leaves sessions valid.
"""

from __future__ import annotations

import base64
import logging
import secrets
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import Connection, Engine, text

from concord.audit import AuditAction, AuditEvent, TargetType, record
from concord.clock import Clock
from concord.errors import OperatorRefusal
from concord.inputs import fold
from concord.ledger.entry import LedgerAction
from concord.ledger.writer import LedgerWriter
from concord.passwords import PasswordHashing

ONE_TIME_LIFETIME = timedelta(hours=24)  # ADR 0021

log = logging.getLogger("concord.operator")


@dataclass(frozen=True)
class Outcome:
    account_id: str
    changed: bool


def servers_left_without_administrator(connection: Connection, account_id: str) -> list[str]:
    """ADM-9: the servers where this account is the only member administrator. `01` builds servers and
    memberships; until then no server exists, so none can be left without one."""
    del connection, account_id
    return []


def _account(connection: Connection, username: str):  # noqa: ANN202
    if connection.execute(text("SELECT count(*) FROM instance")).scalar_one() == 0:
        raise OperatorRefusal("SetupRequired")
    row = connection.execute(text("SELECT id, instance_administrator FROM accounts WHERE username = :u"
                                  " AND state <> 'deleted' FOR UPDATE"), {"u": fold(username)}).one_or_none()
    if row is None:
        raise OperatorRefusal("AccountNotFound")
    return row


def set_instance_administrator(engine: Engine, writer: LedgerWriter, clock: Clock, username: str, *,
                               grant: bool) -> Outcome:
    with engine.connect() as connection:
        row = _account(connection, username)
        if row.instance_administrator == grant:
            connection.rollback()
            return Outcome(row.id, changed=False)
        if not grant and servers_left_without_administrator(connection, row.id):
            connection.rollback()
            raise OperatorRefusal("ServerRequiresAdministrator")
        connection.execute(text("UPDATE accounts SET instance_administrator = :g WHERE id = :id"),
                           {"g": grant, "id": row.id})
        action = AuditAction.INSTANCE_ADMINISTRATOR_GRANT if grant else AuditAction.INSTANCE_ADMINISTRATOR_REVOKE
        record(connection, AuditEvent(action, TargetType.ACCOUNT, row.id, actor_id=None), clock)
        ledgered = LedgerAction.INSTANCE_ADMINISTRATOR_GRANT if grant else LedgerAction.INSTANCE_ADMINISTRATOR_REVOKE
        writer.write(connection, ledgered, {"account": row.id})  # anchors, appends, commits, and marks the entry
    log.info("instance administrator authority %s for account %s by the operator",
             "granted" if grant else "revoked", row.id)
    return Outcome(row.id, changed=True)


def new_one_time_password() -> str:
    """128 bits from the CSPRNG as 26 characters of unpadded base32 (ADR 0021; encoding delegated, DOC-2)."""
    return base64.b32encode(secrets.token_bytes(16)).decode("ascii").rstrip("=")


def reset_password(engine: Engine, writer: LedgerWriter, hashing: PasswordHashing, clock: Clock,
                   username: str) -> str:
    """``concord account reset-password`` (P38; ADR 0020 A9a, M4i; ADR 0021). Returns the one-time password, which
    only the operator sees. In one transaction: the credential becomes the one-time password (replacing any unused
    one), every session ends, a restore lock is cleared, the audit record is written, and the ledger entry commits
    it. A deactivated account stays deactivated."""
    one_time = new_one_time_password()
    stored = hashing.hash(one_time)
    with engine.connect() as connection:
        row = _account(connection, username)
        now = clock.now()
        connection.execute(text(
            "INSERT INTO credentials (account_id, kind, hash, one_time, one_time_spent, expires_at, created_at)"
            " VALUES (:a, 'password', :h, true, false, :exp, :now) ON CONFLICT (account_id, kind) DO UPDATE"
            " SET hash = EXCLUDED.hash, one_time = true, one_time_spent = false, expires_at = EXCLUDED.expires_at"),
            {"a": row.id, "h": stored, "exp": now + ONE_TIME_LIFETIME, "now": now})
        connection.execute(text("DELETE FROM sessions WHERE account_id = :a"), {"a": row.id})
        connection.execute(text("UPDATE accounts SET restore_locked = false WHERE id = :a"), {"a": row.id})
        record(connection, AuditEvent(AuditAction.PASSWORD_RESET_BY_OPERATOR, TargetType.ACCOUNT, row.id,
                                      actor_id=None), clock)
        writer.write(connection, LedgerAction.PASSWORD_CHANGE, {"account": row.id})
    log.info("one-time password issued by the operator for account %s", row.id)
    return one_time
