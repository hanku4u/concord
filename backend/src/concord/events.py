"""The event log and its per-stream order (RT-1 to RT-4; ADR 0020 M1a, M1b; `04` P1 to P6; D1).

``emit`` writes one event row in the caller's transaction, so a state change and its event commit or roll back
together (P4). The stream's counter row is locked ``FOR UPDATE`` and incremented, so within a stream a lower counter
always committed first and a rollback restores the counter, leaving no hole (P5; D1, delegated, DOC-2). Stream rows
are the last locks taken, after every server, channel, invitation, membership, and account row (the global order in
``access.py``), and no order is claimed across streams (P6).

Payloads carry identifiers and metadata only, never a message body, password, credential, or digest (RT-4). Event
names are logical and versioned (P3); their wire form is area 5's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Connection, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql.expression import bindparam

from concord.ids import new_id

EVENT_VERSION = 1


@dataclass(frozen=True)
class Emitted:
    id: str
    stream_kind: str
    stream_id: str
    sequence: int


def next_sequence(connection: Connection, kind: str, stream_id: str) -> int:
    """Lock the stream's counter row (creating it on first use) and take the next counter."""
    connection.execute(text("INSERT INTO streams (kind, id) VALUES (:k, :i) ON CONFLICT DO NOTHING"),
                       {"k": kind, "i": stream_id})
    return connection.execute(text(
        "UPDATE streams SET last_sequence = last_sequence + 1 WHERE kind = :k AND id = :i RETURNING last_sequence"),
        {"k": kind, "i": stream_id}).scalar_one()


_INSERT = text(
    "INSERT INTO events (id, instance, stream_kind, stream_id, stream_sequence, event_type, event_version,"
    " occurred_at, actor_account_id, subject, payload) VALUES (:id, :instance, :kind, :stream, :seq, :type,"
    " :version, :at, :actor, :subject, :payload)").bindparams(bindparam("subject", type_=JSONB),
                                                             bindparam("payload", type_=JSONB))


def emit(connection: Connection, *, instance: str, kind: str, stream_id: str, event_type: str, occurred_at: datetime,
         actor: str | None, subject: dict[str, str], payload: dict[str, Any] | None = None,
         sequence: int | None = None) -> Emitted:
    seq = sequence if sequence is not None else next_sequence(connection, kind, stream_id)
    event = new_id()
    connection.execute(_INSERT, {"id": event, "instance": instance, "kind": kind, "stream": stream_id, "seq": seq,
                                 "type": event_type, "version": EVENT_VERSION, "at": occurred_at, "actor": actor,
                                 "subject": subject, "payload": payload or {}})
    return Emitted(event, kind, stream_id, seq)


def control(connection: Connection, server_id: str, event_type: str, occurred_at: datetime, actor: str | None,
            subject: dict[str, str], instance: str, payload: dict[str, Any] | None = None) -> Emitted:
    """An access-control or list event on the server's control stream (P1d, P3). A channel event's payload says
    whether the channel is private, so delivery can be limited to those who may see it (P16)."""
    return emit(connection, instance=instance, kind="server", stream_id=server_id, event_type=event_type,
                occurred_at=occurred_at, actor=actor, subject={"server": server_id} | subject, payload=payload)


def personal(connection: Connection, account_id: str, event_type: str, occurred_at: datetime, actor: str | None,
             subject: dict[str, str], instance: str) -> Emitted:
    """A personal event on the account's stream (M1a)."""
    return emit(connection, instance=instance, kind="account", stream_id=account_id, event_type=event_type,
                occurred_at=occurred_at, actor=actor, subject=subject)
