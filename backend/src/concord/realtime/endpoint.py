"""The WebSocket endpoint: handshake, subscription, replay, and delivery (WS-1 to WS-9, RT-3, RT-5; `05` P22 to P30;
M2a, M2e, M5a, M5c; ADR 0021 restricted sessions).

The handshake checks the exact ``Origin`` and the session cookie before the upgrade (WS-1, WS-2, WS-5, WS-7) and
counts as authenticated use (A26); a password-change-required session, an unapproved origin, or no session is
refused before the upgrade with one undifferentiated refusal (P23; `02` P38). Frames are JSON:

- server ``hello``: protocol version, connection identifier, release version (P24; the protocol version stands in
  for a schema version until S1b and S4d settle WebSocket versioning);
- client ``subscribe`` with ``stream`` (``kind``, ``id``) and optional ``after`` (the last counter seen; M2a);
- server ``subscribed`` with the stream and its head, or ``subscribe_refused`` (no more than R6h's ``NotFound``,
  also for a stream that no longer exists, since a gone stream and a hidden one must look alike),
  or ``replay_unavailable`` (``ReplayUnavailable``, M2e) when ``after`` is ahead of the head, before the oldest
  retained event, or more than ``REPLAY_LIMIT`` behind; the client then resyncs over HTTP (P28);
- server ``event`` frames in the P26 envelope, authorized at dequeue (RT-5), and ``stream_ended`` when access to a
  subscribed stream is lost (M5c), with the connection kept open (RT-6, WS-9);
- client ``unsubscribe``. Writes never go over the socket (M2f); an unknown or malformed client frame is ignored.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, WebSocket
from starlette.websockets import WebSocketDisconnect
from sqlalchemy import text

from concord import __version__
from concord.auth import CurrentSession, authenticate, record
from concord.ids import new_id
from concord.authlog import AuthCause, AuthEvent, auth_event
from concord.client_source import from_request
from concord.realtime.authorize import event_visible, server_of, stream_visible
from concord.realtime.hub import CLOSE_RESYNC, QUEUE_SIZE, Connection

router = APIRouter()
PROTOCOL = 1
REPLAY_LIMIT = QUEUE_SIZE - 56  # M2e (delegated): 200 events, so one replay fits an empty queue; more overflow (M2c)
KINDS = {"channel", "conversation", "server", "account"}


def envelope(row: Any) -> dict[str, Any]:
    return {"type": "event", "event_id": row.id, "instance_id": row.instance, "stream_kind": row.stream_kind,
            "stream_id": row.stream_id, "stream_sequence": row.stream_sequence, "event_type": row.event_type,
            "event_version": row.event_version, "occurred_at": row.occurred_at.isoformat(),
            "actor_account_id": row.actor_account_id, "subject": row.subject, "payload": row.payload}


def _handshake(websocket: WebSocket) -> CurrentSession | None:
    app = websocket.app
    if not app.state.config.origins.approves(websocket.headers.get("origin")):
        auth_event(AuthEvent.HANDSHAKE_REFUSED, source=from_request(websocket),
                   cause=AuthCause.ORIGIN_NOT_APPROVED)
        return None
    current = authenticate(websocket, record_use=False)  # type: ignore[arg-type]
    if current is None:
        return None  # `authenticate` logged the cause (A11)
    if current.password_change_required:
        auth_event(AuthEvent.HANDSHAKE_REFUSED, source=from_request(websocket), account_id=current.account_id,
                   cause=AuthCause.PASSWORD_CHANGE_REQUIRED)
        return None
    record(websocket, current)  # a handshake is authenticated use (A26)  # type: ignore[arg-type]
    return current


@router.websocket("/events")
async def events(websocket: WebSocket) -> None:
    hub = websocket.app.state.hub
    current = await asyncio.to_thread(_handshake, websocket)
    if current is None:
        await websocket.close(code=1008)  # before accept: an HTTP 403, never a post-upgrade frame (P23)
        return
    await websocket.accept()
    connection = Connection(current.session_id, current.account_id, asyncio.get_running_loop())
    hub.connections.add(connection)
    await websocket.send_json({"type": "hello", "protocol": PROTOCOL, "connection_id": new_id(),
                               "release_version": __version__})
    sender = asyncio.create_task(_send_loop(websocket, connection, current))
    closing = asyncio.create_task(connection.closed.wait())
    try:
        while connection.close_code is None:
            receive = asyncio.create_task(websocket.receive_text())
            done, _ = await asyncio.wait({receive, sender, closing}, return_when=asyncio.FIRST_COMPLETED)
            if sender in done or closing in done:
                receive.cancel()
                break
            await _handle(websocket, connection, current, receive.result())
        if sender.done() and sender.exception() is not None and connection.close_code is None:
            connection.close(CLOSE_RESYNC)  # a failed sender: queued rows may be lost, so the client resyncs (P8)
    except WebSocketDisconnect:
        pass  # the client went away
    except Exception:  # noqa: BLE001 - a failed handler: the client resyncs (P8)
        connection.close(CLOSE_RESYNC)
    finally:
        hub.connections.discard(connection)
        sender.cancel()
        closing.cancel()
        if connection.close_code is not None:
            try:
                await websocket.close(code=connection.close_code)
            except Exception:  # noqa: BLE001
                pass


async def _handle(websocket: WebSocket, connection: Connection, current: CurrentSession, raw: str) -> None:
    try:
        frame = json.loads(raw)
        kind, stream = frame["stream"]["kind"], frame["stream"]["id"]
    except (ValueError, KeyError, TypeError):
        return  # an unknown or malformed client frame is ignored
    if frame.get("type") == "unsubscribe":
        connection.unsubscribe((kind, stream))
        return
    if frame.get("type") != "subscribe" or kind not in KINDS or not isinstance(stream, str):
        return
    after = frame.get("after")
    result = await asyncio.to_thread(_subscribe, websocket, current, kind, stream, after)
    if result["type"] == "subscribed":
        connection.subscribe((kind, stream), result["from"], result.get("server"))
        websocket.app.state.hub.notify()
    result.pop("from", None)
    result.pop("server", None)
    await websocket.send_json(result)


def _subscribe(websocket: WebSocket, current: CurrentSession, kind: str, stream: str, after: Any) -> dict[str, Any]:
    with websocket.app.state.engine.connect() as db:
        if not stream_visible(db, kind, stream, current):  # checked at subscribe and reconnect (M5a)
            return {"type": "subscribe_refused", "stream": {"kind": kind, "id": stream}, "domain_error": "NotFound"}
        head = db.execute(text("SELECT last_sequence FROM streams WHERE kind = :k AND id = :i"),
                          {"k": kind, "i": stream}).scalar() or 0
        server = server_of(db, kind, stream)
        if after is None:
            return {"type": "subscribed", "stream": {"kind": kind, "id": stream}, "head": head, "from": head,
                    "server": server}
        oldest = db.execute(text("SELECT min(stream_sequence) FROM events WHERE stream_kind = :k AND stream_id = :i"),
                            {"k": kind, "i": stream}).scalar()
        unusable = (not isinstance(after, int) or isinstance(after, bool) or after < 0 or after > head or head - after > REPLAY_LIMIT
                    or (after < head and (oldest is None or oldest > after + 1)))
        if unusable:
            return {"type": "replay_unavailable", "stream": {"kind": kind, "id": stream},
                    "domain_error": "ReplayUnavailable", "head": head}
        return {"type": "subscribed", "stream": {"kind": kind, "id": stream}, "head": head, "from": after,
                "server": server}


async def _send_loop(websocket: WebSocket, connection: Connection, current: CurrentSession) -> None:
    while connection.close_code is None:
        await connection.ready.wait()
        connection.ready.clear()
        if connection.recheck:  # a control event moved a followed server: re-check every subscription (P18)
            connection.recheck = False
            for stream in list(connection.snapshot()):
                if not await asyncio.to_thread(_subscribable, websocket, stream, current):
                    await _end(websocket, connection, stream)
        for row in connection.take():
            stream = (row.stream_kind, row.stream_id)
            if not connection.subscribed(stream):
                continue  # unsubscribed or ended meanwhile
            if await asyncio.to_thread(_authorized, websocket, row, current):
                await websocket.send_json(envelope(row))
            elif not await asyncio.to_thread(_subscribable, websocket, stream, current):
                await _end(websocket, connection, stream)


async def _end(websocket: WebSocket, connection: Connection, stream: tuple[str, str]) -> None:
    if connection.unsubscribe(stream):  # once per subscription (P18)
        await websocket.send_json({"type": "stream_ended", "stream": {"kind": stream[0], "id": stream[1]}})


def _subscribable(websocket: WebSocket, stream: tuple[str, str], current: CurrentSession) -> bool:
    with websocket.app.state.engine.connect() as db:
        return stream_visible(db, stream[0], stream[1], current)


def _authorized(websocket: WebSocket, row: Any, current: CurrentSession) -> bool:
    with websocket.app.state.engine.connect() as db:
        return event_visible(db, row, current)
