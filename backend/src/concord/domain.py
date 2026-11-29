"""Instance-qualified lookups and membership positions (ID-1, ID-4, ADM-1 to ADM-3, ADM-6; `01` "Instance-aware
identity", "Role ladder").

Every reference is qualified by the instance that owns it: a local identifier is unique only within its instance,
so each lookup filters on the instance as well as the identifier, and a reference qualified with another instance
resolves to nothing.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Connection, text

from concord.authz.ladder import Position, effective_position, is_server_administrator


@dataclass(frozen=True)
class Ref:
    instance: str
    id: str


def resolve_account(connection: Connection, ref: Ref) -> str | None:
    return connection.execute(text("SELECT id FROM accounts WHERE id = :id AND instance = :i AND state <> 'deleted'"),
                              {"id": ref.id, "i": ref.instance}).scalar_one_or_none()


def resolve_server(connection: Connection, ref: Ref) -> str | None:
    return connection.execute(text("SELECT id FROM servers WHERE id = :id AND instance = :i"),
                              {"id": ref.id, "i": ref.instance}).scalar_one_or_none()


def resolve_channel(connection: Connection, ref: Ref) -> str | None:
    return connection.execute(text("SELECT c.id FROM channels c JOIN servers s ON s.id = c.server_id"
                                   " WHERE c.id = :id AND s.instance = :i"),
                              {"id": ref.id, "i": ref.instance}).scalar_one_or_none()


POSITIONS = {"member": Position.MEMBER, "administrator": Position.ADMINISTRATOR}
STORED = {v: k for k, v in POSITIONS.items()}


@dataclass(frozen=True)
class Membership:
    server_id: str
    account_id: str
    position: Position
    instance_administrator: bool

    @property
    def is_server_administrator(self) -> bool:
        """A member holding Administrator, or an instance administrator who is a current member (ADM-6)."""
        return is_server_administrator(is_member=True, position=self.position,
                                       instance_administrator=self.instance_administrator)

    @property
    def effective(self) -> Position:
        """The position permission checks resolve against (ADM-6)."""
        return effective_position(is_member=True, position=self.position,  # type: ignore[return-value]
                                  instance_administrator=self.instance_administrator)


def membership(connection: Connection, server_id: str, account_id: str, *, lock: bool = False) -> Membership | None:
    """``lock`` takes a share lock: the membership cannot end or change position until the transaction finishes."""
    row = connection.execute(text(
        "SELECT m.position, a.instance_administrator FROM memberships m JOIN accounts a ON a.id = m.account_id"
        " WHERE m.server_id = :s AND m.account_id = :a" + (" FOR SHARE OF m" if lock else "")),
        {"s": server_id, "a": account_id}).one_or_none()
    if row is None:
        return None
    return Membership(server_id, account_id, POSITIONS[row.position], row.instance_administrator)
