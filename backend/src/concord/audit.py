"""The audit writer (AUD-1 to AUD-5; ADR 0020 A18a, A18e; `03` "Denied records", R6k and R6p).

- ``record`` writes inside the audited action's own transaction (R6k, delegated: one PostgreSQL transaction), so a
  record that cannot be written fails the action and changes no state (AUD-4). The failure is ``AuditWriteFailed``.
- ``record_denied`` writes a refused audited action's record in its own transaction, after the refused transaction
  rolled back. If that write fails, the refusal is still returned and the failure is logged without content.
- A record holds only the A18e fields. Every field is a fixed vocabulary word or an identifier checked for the
  opaque-identifier shape, so free text such as a message body or conversation text cannot reach it. The shape check
  cannot tell an identifier from a secret of the same shape, so callers pass row identifiers only, never a credential,
  digest, or invitation code (AUD-2). The table's CHECK constraints repeat these rules for any raw insert.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from sqlalchemy import Connection, Engine, text

from concord.clock import Clock
from concord.errors import DomainError
from concord.ids import is_id, new_id

log = logging.getLogger("concord.audit")


class AuditAction(StrEnum):
    # AUD-1
    SESSION_END_BY_ADMINISTRATOR = "session_end_by_administrator"
    DM_VIEW_BY_INSTANCE_ADMINISTRATOR = "dm_view_by_instance_administrator"
    PREVIOUS_VERSION_VIEW = "previous_version_view"
    MESSAGE_DELETE_BY_ADMINISTRATOR = "message_delete_by_administrator"  # also an agent reply (`09` P13, as MSG-6)
    SERVER_RECOVERY = "server_recovery"
    # ADR 0020 A18a
    OWN_PASSWORD_CHANGE = "own_password_change"
    INSTANCE_ADMINISTRATOR_GRANT = "instance_administrator_grant"
    INSTANCE_ADMINISTRATOR_REVOKE = "instance_administrator_revoke"
    PASSWORD_RESET_BY_OPERATOR = "password_reset_by_operator"
    ACCOUNT_DEACTIVATE = "account_deactivate"
    ACCOUNT_REACTIVATE = "account_reactivate"
    ROLE_APPOINT = "role_appoint"
    ROLE_DEMOTE = "role_demote"
    MEMBER_REMOVE = "member_remove"
    PRIVATE_CHANNEL_ACCESS_CHANGE = "private_channel_access_change"
    CHANNEL_DELETE = "channel_delete"
    SERVER_DELETE = "server_delete"
    RESTORE = "restore"


class TargetType(StrEnum):
    ACCOUNT = "account"
    SESSION = "session"
    CONVERSATION = "conversation"
    MESSAGE = "message"
    SERVER = "server"
    CHANNEL = "channel"
    RESTORE = "restore"


Outcome = Literal["succeeded", "denied"]


@dataclass(frozen=True)
class AuditEvent:
    action: AuditAction
    target_type: TargetType
    target_id: str
    actor_id: str | None  # None means the operator, acting through the command line
    server_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.action, AuditAction) or not isinstance(self.target_type, TargetType):
            raise ValueError("audit action and target type come from the fixed vocabulary")
        for name in ("target_id", "actor_id", "server_id"):
            value = getattr(self, name)
            if value is not None and not is_id(value):
                raise ValueError(f"audit {name} must be an opaque identifier, never free text (AUD-2)")


_INSERT = text(
    "INSERT INTO audit_records (id, occurred_at, actor_kind, actor_id, action, target_type, target_id, server_id,"
    " outcome) VALUES (:id, :at, :kind, :actor, :action, :ttype, :tid, :server, :outcome)"
)


def _params(event: AuditEvent, outcome: Outcome, clock: Clock) -> dict[str, object]:
    return {
        "id": new_id(),
        "at": clock.now(),
        "kind": "operator" if event.actor_id is None else "account",
        "actor": event.actor_id,
        "action": event.action.value,
        "ttype": event.target_type.value,
        "tid": event.target_id,
        "server": event.server_id,
        "outcome": outcome,
    }


def record(connection: Connection, event: AuditEvent, clock: Clock) -> None:
    """Write a succeeded record in the action's transaction. A failure aborts the action (AUD-4)."""
    # No savepoint: a failed INSERT leaves PostgreSQL's transaction aborted, so even a caller that catches the error
    # cannot commit the action without its record (fail-closed).
    try:
        connection.execute(_INSERT, _params(event, "succeeded", clock))
    except Exception as exc:  # noqa: BLE001 - reported by type only
        log.error("AuditWriteFailed: %s for %s", type(exc).__name__, event.action.value)
        raise DomainError.named("AuditWriteFailed") from None


def record_denied(engine: Engine, event: AuditEvent, clock: Clock) -> None:
    """Write a denied record after the refused action rolled back (R6p). Never raises."""
    try:
        with engine.begin() as connection:
            connection.execute(_INSERT, _params(event, "denied", clock))
    except Exception as exc:  # noqa: BLE001
        log.error("denied audit record not written: %s for %s", type(exc).__name__, event.action.value)
