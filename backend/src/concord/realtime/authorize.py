"""Delivery-time authorization of one event for one connection's account (RT-5, RT-6; `04` P16, P17; M5d).

- A channel event: the account must currently see the channel.
- A conversation event: the account must be a participant; an instance administrator who is not one receives no
  live DM events (M5d).
- A server-control event: the account must be a current member, and an event about a private channel (its
  payload's ``private``) also needs current visibility of that channel. An account that has just lost access learns
  it only through ``stream_ended`` (P16, P18), never through the event's details. A deleted server's subscribers
  therefore get ``stream_ended`` (M5c), not ``server.deleted``.
- A personal event: the account's own stream only.
"""

from __future__ import annotations

from sqlalchemy import Connection, text

from concord.access import can_see, load_channel, member_of
from concord.auth import CurrentSession
from concord.errors import DomainError


def server_of(connection: Connection, kind: str, stream: str) -> str | None:
    if kind == "server":
        return stream
    if kind == "channel":
        return connection.execute(text("SELECT server_id FROM channels WHERE id = :c"), {"c": stream}).scalar()
    return None


def stream_visible(connection: Connection, kind: str, stream: str, current: CurrentSession) -> bool:
    """Whether the account may subscribe to the stream at all (M5a); refusal discloses no more than R6h."""
    try:
        if kind == "channel":
            channel = load_channel(connection, stream, current)
            return can_see(connection, channel, member_of(connection, channel.server_id, current))
        if kind == "conversation":
            return connection.execute(text(
                "SELECT 1 FROM conversations WHERE id = :c AND instance = :i AND :a IN (account_low, account_high)"),
                {"c": stream, "i": current.instance, "a": current.account_id}).first() is not None
        if kind == "server":
            member_of(connection, stream, current)
            return True
        if kind == "account":
            return stream == current.account_id
    except DomainError:
        return False
    return False


def event_visible(connection: Connection, event, current: CurrentSession) -> bool:  # noqa: ANN001
    if event.stream_kind != "server":
        return stream_visible(connection, event.stream_kind, event.stream_id, current)
    subject = event.subject or {}
    if not stream_visible(connection, "server", event.stream_id, current):
        return False
    channel = subject.get("channel")
    if channel and (event.payload or {}).get("private"):
        exists = connection.execute(text("SELECT 1 FROM channels WHERE id = :c"), {"c": channel}).first()
        if not exists:  # a deleted private channel: its administrators learn of it, nobody else
            return member_of(connection, event.stream_id, current).is_server_administrator
        return stream_visible(connection, "channel", channel, current)
    return True
