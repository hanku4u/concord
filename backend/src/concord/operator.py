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
    """ADM-9: the servers where removing this account's instance-administrator authority would leave no member
    administrator (`01` stage 4). Locks the account's servers in identifier order."""
    from concord.memberships import servers_left_without_administrator as left

    return left(connection, account_id, dropping_authority=True)


def _lock_servers_first(connection: Connection, username: str) -> None:
    from concord.memberships import lock_servers_of

    account = connection.execute(text("SELECT id FROM accounts WHERE username = :u"), {"u": fold(username)}).scalar()
    if account is not None:
        lock_servers_of(connection, account)


def _instance(connection: Connection) -> str:
    return connection.execute(text("SELECT identity FROM instance WHERE id = 1")).scalar_one()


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
        # The global lock order: the account's servers first, then the account row. Both directions change the
        # account's server-administrator status on each server it belongs to, so each gets a control event.
        _lock_servers_first(connection, username)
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
        from concord.events import control

        now = clock.now()
        for server in connection.execute(text("SELECT server_id FROM memberships WHERE account_id = :a"
                                              " ORDER BY server_id COLLATE \"C\""), {"a": row.id}).scalars().all():
            control(connection, server, "role.instance_authority_changed", now, None,
                    {"account": row.id}, _instance(connection))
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


def set_deactivated(engine: Engine, writer: LedgerWriter, clock: Clock, username: str, *, deactivate: bool) -> Outcome:
    """``concord account deactivate`` and ``reactivate`` (ADR 0020 Q15a; MSG-13). Deactivation blocks sign-in and
    ends every session; memberships and positions stay (ADM-9 still counts them; ADM-15). Audited with "operator" as
    the actor and ledgered; a change to the state already in force changes nothing and writes neither."""
    with engine.connect() as connection:
        row = _account(connection, username)
        state = connection.execute(text("SELECT state FROM accounts WHERE id = :a"), {"a": row.id}).scalar_one()
        target = "deactivated" if deactivate else "active"
        if state == target:
            connection.rollback()
            return Outcome(row.id, changed=False)
        connection.execute(text("UPDATE accounts SET state = :s WHERE id = :a"), {"s": target, "a": row.id})
        if deactivate:
            connection.execute(text("DELETE FROM sessions WHERE account_id = :a"), {"a": row.id})
        action = AuditAction.ACCOUNT_DEACTIVATE if deactivate else AuditAction.ACCOUNT_REACTIVATE
        record(connection, AuditEvent(action, TargetType.ACCOUNT, row.id, actor_id=None), clock)
        ledgered = LedgerAction.ACCOUNT_DEACTIVATE if deactivate else LedgerAction.ACCOUNT_REACTIVATE
        writer.write(connection, ledgered, {"account": row.id})
    log.info("account %s %s by the operator", row.id, "deactivated" if deactivate else "reactivated")
    return Outcome(row.id, changed=True)
