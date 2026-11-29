"""The message write path and history reads (MSG-1 to MSG-4, RT-1 to RT-4, RT-7; ADR 0020 Q13a to Q13e, Q14a, M4e;
ADR 0021 R7a; `04` P4, P5; `01` "Message").

Every write authorizes first, then writes the message (or its new version), takes the next counter on its stream,
and writes the event, all in one transaction (P4, P5). The message row carries its creation counter, so history uses
delivery order; an edit's event takes a later counter and does not reorder the message (P5). An edit locks the
message row, so an edit and a delete of one message are serialized (M4e).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import Connection, text

from concord.events import emit
from concord.ids import new_id

EDIT_WINDOW = timedelta(hours=24)  # MSG-1; an edit at or after creation + 24 hours is refused
DELETED_AUTHOR = "Deleted account"  # Q15b


@dataclass(frozen=True)
class Written:
    id: str
    sequence: int
    created_at: datetime


def write(connection: Connection, *, instance: str, kind: str, container: str, author: str, body: str,
          now: datetime) -> Written:
    """Create a message in a channel or conversation, with its ``message.created`` event, in the caller's
    transaction. The caller has authorized the author for the container."""
    from concord.events import next_sequence

    message = new_id()
    seq = next_sequence(connection, kind, container)
    column = "channel_id" if kind == "channel" else "conversation_id"
    connection.execute(text(
        f"INSERT INTO messages (id, {column}, author_account_id, body, created_at, stream_sequence)"
        " VALUES (:m, :c, :a, :b, :t, :s)"), {"m": message, "c": container, "a": author, "b": body, "t": now, "s": seq})
    emit(connection, instance=instance, kind=kind, stream_id=container, event_type="message.created",
         occurred_at=now, actor=author, subject={"message": message, kind: container},
         payload={"author_kind": "account", "author": author, "created_at": now.isoformat()}, sequence=seq)
    return Written(message, seq, now)


def edit(connection: Connection, *, instance: str, kind: str, container: str, message: str, editor: str, body: str,
         now: datetime, previous: str) -> int:
    """Replace the current text, keeping the replaced one as a previous version (MSG-2), with ``message.edited``."""
    version = connection.execute(text("SELECT coalesce(max(version), 0) + 1 FROM message_versions"
                                      " WHERE message_id = :m"), {"m": message}).scalar_one()
    connection.execute(text("INSERT INTO message_versions (message_id, version, body, replaced_at)"
                            " VALUES (:m, :v, :b, :t)"), {"m": message, "v": version, "b": previous, "t": now})
    connection.execute(text("UPDATE messages SET body = :b, edited_at = :t WHERE id = :m"),
                       {"b": body, "t": now, "m": message})
    event = emit(connection, instance=instance, kind=kind, stream_id=container, event_type="message.edited",
                 occurred_at=now, actor=editor, subject={"message": message, kind: container},
                 payload={"edited_at": now.isoformat()})
    return event.sequence


def history(connection: Connection, kind: str, container: str, *, before: int | None, limit: int) -> list:
    """A page of messages, newest first by creation counter; tombstones included (Q13e)."""
    column = "channel_id" if kind == "channel" else "conversation_id"
    return connection.execute(text(
        f"SELECT m.id, m.author_account_id, a.username, a.display_name, a.state, m.body, m.created_at,"
        f" m.edited_at, m.deleted_at, m.stream_sequence FROM messages m LEFT JOIN accounts a"
        f" ON a.id = m.author_account_id WHERE m.{column} = :c AND (CAST(:before AS bigint) IS NULL"
        f" OR m.stream_sequence < :before) ORDER BY m.stream_sequence DESC LIMIT :limit"),
        {"c": container, "before": before, "limit": limit}).all()
