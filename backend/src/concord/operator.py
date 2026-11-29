"""``concord admin grant`` and ``revoke``: instance-administrator authority by operator command only (ADM-8, ADM-9,
MSG-13; ADR 0020 A10d, A10e, O9h; `02` P49).

A successful run changes the flag, writes an audit record with "operator" as actor, and commits through the ledger
writer with one entry (account and time), in one transaction. A repeated grant, a revoke from an account without
the authority, a refused revoke, and an unknown username change nothing and write neither. Authority is read from
the database on every check, so it takes effect without a new sign-in, and a revoke leaves sessions valid.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import Connection, Engine, text

from concord.audit import AuditAction, AuditEvent, TargetType, record
from concord.clock import Clock
from concord.errors import OperatorRefusal
from concord.inputs import fold
from concord.ledger.entry import LedgerAction
from concord.ledger.writer import LedgerWriter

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
