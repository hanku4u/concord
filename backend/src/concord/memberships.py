"""Membership changes and the member-administrator invariant (ADM-9 to ADM-12, ADM-14, ADM-15, SRV-9, SRV-14; ADR
0020 Q6e, Q11c to Q11g, R2a to R2g, R4e, R6f, R6g; ADR 0021 ADM-15, ADM-15a; `01` stage 4).

- A server administrator is a current member holding Administrator or a current member with instance-administrator
  authority (ADM-6). ADM-9 counts every one of them, deactivated and restore-locked included; recovery's
  precondition counts only usable ones (ADM-15).
- Every operation that could leave a server with none locks the server row first (``FOR UPDATE``), so concurrent
  departures, demotions, and authority removals are serialized and the count is read after any earlier one committed
  (ADM-9's concurrency mechanism, delegated, DOC-2). Operations over several servers lock them in identifier order.
- A departure (leaving, removal, account deletion) ends the membership, which clears its private-channel grants and
  creator entitlement through the foreign keys (SRV-8), and invalidates the departing member's unaccepted invitations
  to that server by setting their revocation time (SRV-14).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Connection, text

_ADMINS = ("SELECT m.account_id, a.state, a.restore_locked, m.position, a.instance_administrator"
           " FROM memberships m JOIN accounts a ON a.id = m.account_id WHERE m.server_id = :s"
           " AND (m.position = 'administrator' OR a.instance_administrator)")


def lock_server(connection: Connection, server_id: str) -> None:
    connection.execute(text("SELECT 1 FROM servers WHERE id = :s FOR UPDATE"), {"s": server_id})


def lock_servers_of(connection: Connection, account_id: str) -> list[str]:
    """Lock every server the account belongs to, in identifier order; returns their identifiers."""
    return list(connection.execute(text(
        "SELECT s.id FROM servers s JOIN memberships m ON m.server_id = s.id WHERE m.account_id = :a"
        " ORDER BY s.id COLLATE \"C\" FOR UPDATE OF s"), {"a": account_id}).scalars())


def administrators(connection: Connection, server_id: str, *, usable_only: bool = False) -> list[str]:
    rows = connection.execute(text(_ADMINS), {"s": server_id}).all()
    return [r.account_id for r in rows
            if not usable_only or (r.state == "active" and not r.restore_locked)]


def leaves_none(connection: Connection, server_id: str, account_id: str, *, departing: bool = False,
                demoting: bool = False, dropping_authority: bool = False) -> bool:
    """Whether the change would leave the server with no member administrator (ADM-9). The caller holds the lock."""
    remaining = 0
    for r in connection.execute(text(_ADMINS), {"s": server_id}).all():
        if r.account_id != account_id:
            remaining += 1
            continue
        if departing:
            continue
        position = "member" if demoting else r.position
        authority = False if dropping_authority else r.instance_administrator
        if position == "administrator" or authority:
            remaining += 1
    return remaining == 0


def servers_left_without_administrator(connection: Connection, account_id: str, *, departing: bool = False,
                                       dropping_authority: bool = False) -> list[str]:
    """The account's servers where the change would leave none; locks them all, in identifier order."""
    return [s for s in lock_servers_of(connection, account_id)
            if leaves_none(connection, s, account_id, departing=departing, dropping_authority=dropping_authority)]


def depart(connection: Connection, server_id: str, account_id: str, now: datetime) -> None:
    """End a membership: grants and creator entitlement clear through the foreign keys (SRV-8), and the member's
    unaccepted, unrevoked invitations to this server are invalidated (SRV-14)."""
    connection.execute(text(
        "UPDATE invitations SET revoked_at = :now WHERE server_id = :s AND issuer_account_id = :a"
        " AND accepted_at IS NULL AND revoked_at IS NULL"), {"s": server_id, "a": account_id, "now": now})
    connection.execute(text("DELETE FROM memberships WHERE server_id = :s AND account_id = :a"),
                       {"s": server_id, "a": account_id})
