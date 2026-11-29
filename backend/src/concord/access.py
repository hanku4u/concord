"""Who can see and manage servers and channels (ADM-6, SRV-3 to SRV-8; ADR 0020 R4a to R4j, R6h; `01` "Server",
"Channel"; `03` stages 2 and 3).

- A non-member, including a non-member instance administrator, gets ``NotFound`` for the server and everything in it
  (R6h). A member who can see a resource but lacks the permission gets ``Forbidden``.
- A non-private channel is visible to every member (SRV-4). A private channel is visible to its creator while the
  creator has access, to members with a grant, and to every server administrator (SRV-5).
- A channel is managed (R4g) by a server administrator or by its creator while the creator has access. A creator's
  entitlement ends when their membership does (the foreign key clears it; SRV-8, R4h); a revoked creator has no
  access (SRV-7), and no grant of their own restores it. A creator who counts as a server administrator cannot be
  revoked (SRV-7); one who loses that status becomes revocable from that moment (Q10d).
- A refused audited action writes one "denied" record after its rollback (`03` R6p), through ``audited``; a failure
  such as an unavailable ledger or audit store is not a refusal and writes none.
- Lock order, everywhere: server rows (an account's several servers in identifier order), then the channel row, then
  invitation rows, then memberships, then the conversation row, then the message row, then account rows, then stream
  counter rows (several in a stable order), so no two actions can deadlock.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import Connection, text

from concord.audit import AuditAction, AuditEvent, TargetType, record_denied
from concord.auth import CurrentSession
from concord.ids import is_id
from concord.domain import Membership, membership
from concord.errors import DomainError, forbidden, not_found


@dataclass(frozen=True)
class Channel:
    id: str
    server_id: str
    name: str
    private: bool
    creator_account_id: str | None
    creator_access_revoked: bool


REFUSALS = frozenset({"Forbidden", "NotFound", "NotAMember", "MemberRemovalForbidden", "ServerRequiresAdministrator",
                      "LastChannelDeletionForbidden", "RecoveryNotRequired", "RecoveryTargetUnusable",
                      "ServerNameConfirmationMismatch"})  # `03` R6p


def _is_refusal(exc: DomainError) -> bool:
    return exc.domain_error in REFUSALS or exc.category in ("forbidden", "not_found")


@contextmanager
def audited(request, action: AuditAction, target_type: TargetType, target_id: str,  # noqa: ANN001
            current: CurrentSession, server_id: str | None) -> Iterator[None]:
    """Wrap an audited action: a ``DomainError`` refusal (Forbidden, NotFound, NotAMember, or the action's own
    identifier) rolls back and then writes one "denied" record for a well-formed target (`03` R6p)."""
    try:
        yield
    except DomainError as exc:
        if _is_refusal(exc) and is_id(target_id) and (server_id is None or is_id(server_id)):
            record_denied(request.app.state.engine,
                          AuditEvent(action, target_type, target_id, current.account_id, server_id=server_id),
                          request.app.state.clock)
        raise


def is_instance_administrator(connection: Connection, current: CurrentSession) -> bool:
    """Read under a share lock on every check, so a concurrent revoke waits for this transaction or is seen
    (ADM-8)."""
    return bool(connection.execute(text("SELECT instance_administrator FROM accounts WHERE id = :a FOR SHARE"),
                                   {"a": current.account_id}).scalar_one())


def member_of(connection: Connection, server_id: str, current: CurrentSession, *, lock: bool = False) -> Membership:
    """The caller's membership of a server on its own instance, or ``NotFound`` (R6h)."""
    exists = connection.execute(text("SELECT 1 FROM servers WHERE id = :s AND instance = :i"),
                                {"s": server_id, "i": current.instance}).first()
    held = membership(connection, server_id, current.account_id, lock=lock) if exists else None
    if held is None:
        raise not_found()
    return held


def load_channel(connection: Connection, channel_id: str, current: CurrentSession, *,
                 lock: bool | str = False) -> Channel:
    row = connection.execute(text(
        "SELECT c.id, c.server_id, c.name, c.private, c.creator_account_id, c.creator_access_revoked FROM channels c"
        " JOIN servers s ON s.id = c.server_id WHERE c.id = :c AND s.instance = :i"
        + (" FOR SHARE OF c" if lock == "share" else " FOR UPDATE OF c" if lock else "")),
        {"c": channel_id, "i": current.instance}).one_or_none()
    if row is None:
        raise not_found()
    return Channel(*row)


def creator_has_access(channel: Channel, account_id: str) -> bool:
    return channel.creator_account_id == account_id and not (channel.private and channel.creator_access_revoked)


def has_grant(connection: Connection, channel: Channel, account_id: str) -> bool:
    return connection.execute(text("SELECT 1 FROM channel_grants WHERE channel_id = :c AND account_id = :a"),
                              {"c": channel.id, "a": account_id}).first() is not None


def can_see(connection: Connection, channel: Channel, held: Membership) -> bool:
    if not channel.private or held.is_server_administrator:
        return True
    if channel.creator_account_id == held.account_id:  # the creator's access is the revocation flag alone
        return creator_has_access(channel, held.account_id)
    return has_grant(connection, channel, held.account_id)


def can_manage(channel: Channel, held: Membership) -> bool:
    return held.is_server_administrator or creator_has_access(channel, held.account_id)


def visible_channel(connection: Connection, channel_id: str, current: CurrentSession, *,
                    lock: bool | str = False) -> tuple[Channel, Membership]:
    """A channel the caller can see, with their membership; anything else is ``NotFound`` (R6h). With ``lock``, the
    server row (share), the channel row (``FOR UPDATE``, or ``FOR SHARE`` with ``lock="share"``, as a send or edit
    uses), and the caller's membership (share) are locked, in that order."""
    if lock:
        connection.execute(text("SELECT 1 FROM servers s JOIN channels c ON c.server_id = s.id WHERE c.id = :c"
                                " FOR SHARE OF s"), {"c": channel_id})
    channel = load_channel(connection, channel_id, current, lock=lock)
    held = member_of(connection, channel.server_id, current, lock=lock)
    if not can_see(connection, channel, held):
        raise not_found()
    return channel, held


def can_post(connection: Connection, channel_id: str, current: CurrentSession) -> bool:
    """Everyone who can see a channel can send in it (SRV-4, SRV-5; `01` T24, T28). `04`'s send uses this."""
    try:
        visible_channel(connection, channel_id, current)
    except DomainError:
        return False
    return True


def managed_channel(connection: Connection, channel_id: str, current: CurrentSession, *,
                    lock: bool = False) -> tuple[Channel, Membership]:
    channel, held = visible_channel(connection, channel_id, current, lock=lock)
    if not can_manage(channel, held):
        raise forbidden()
    return channel, held
