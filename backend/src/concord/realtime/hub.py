"""The in-process dispatcher (`04` P7, P8; M2b to M2h; WS-8, WS-9).

One task per process. On each wake-up (a commit's ``notify``, or the 500 ms safety net, M2h delegated) it reads the
committed counter of every stream someone subscribes to, and for each stream that moved it reads the new events in
counter order and puts them on each subscriber's bounded queue (P7). Because each stream's counter is assigned under
a row lock held to commit (D1), a committed counter has every lower counter committed before it, so reading up to it
skips nothing; no global watermark is used (RT-2, P6).

Each connection authorizes every event when it dequeues it (RT-5, P17). A queue that overflows closes its connection
with "resync required" rather than dropping an authorized event (M2c). The same tick checks every connection's
session still exists, so a sign-out, revocation, cap revocation, or password change closes its sockets at that tick, by
whichever process ended the session (WS-8, WS-9); a fuller revalidation, which also catches expiry, runs every 30
seconds (A23a). A session ended anywhere closes its sockets at the next tick, within the safety-net interval.
Failures are logged with bounded frequency; lag and queue-depth metrics (P7) are `06` stage 7's observability.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import Engine, text

from concord.sessions import IDLE_TIMEOUT

log = logging.getLogger("concord.realtime")

QUEUE_SIZE = 256  # M2d (delegated)
SAFETY_NET_SECONDS = 0.5  # M2h (delegated)
REVALIDATE_SECONDS = 30.0  # WS-8
CLOSE_SESSION_ENDED = 4001  # revoked, signed out, or expired (A23a; code delegated, A23c)
CLOSE_SESSION_RENEWED = 4002  # replaced by a password change (P48; A23c)
CLOSE_RESYNC = 4003  # queue overflow or a purged gap, "resync required" (M2c, P10b; S5b)


@dataclass(eq=False)
class Connection:
    session_id: str
    account_id: str
    loop: asyncio.AbstractEventLoop
    pending: deque = field(default_factory=deque)  # bounded by QUEUE_SIZE under ``lock``
    lock: threading.Lock = field(default_factory=threading.Lock)
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    closed: asyncio.Event = field(default_factory=asyncio.Event)  # the endpoint closes the socket on this
    positions: dict[tuple[str, str], int] = field(default_factory=dict)  # last sequence queued per stream
    generations: dict[tuple[str, str], int] = field(default_factory=dict)  # bumped by every (re)subscription
    servers: dict[tuple[str, str], str] = field(default_factory=dict)  # each channel or server stream's server
    recheck: bool = False  # set when a control event moved a server this connection follows (P18)
    close_code: int | None = None

    def close(self, code: int) -> None:
        """From any thread."""
        with self.lock:
            if self.close_code is not None:
                return
            self.close_code = code
        self.loop.call_soon_threadsafe(self.closed.set)
        self.loop.call_soon_threadsafe(self.ready.set)

    # Positions are shared between the event loop and the dispatcher thread, so every access holds ``lock``.
    def subscribe(self, stream: tuple[str, str], start: int, server: str | None) -> None:
        with self.lock:
            self.positions[stream] = start
            self.generations[stream] = self.generations.get(stream, 0) + 1
            if server:
                self.servers[stream] = server

    def unsubscribe(self, stream: tuple[str, str]) -> bool:
        with self.lock:
            self.generations[stream] = self.generations.get(stream, 0) + 1
            self.servers.pop(stream, None)
            return self.positions.pop(stream, None) is not None

    def snapshot(self) -> dict[tuple[str, str], tuple[int, int]]:
        with self.lock:
            return {s: (p, self.generations.get(s, 0)) for s, p in self.positions.items()}

    def subscribed(self, stream: tuple[str, str]) -> bool:
        with self.lock:
            return stream in self.positions

    def offer_at(self, stream: tuple[str, str], generation: int, row: Any) -> bool:
        """Queue ``row`` and advance the position, unless the subscription changed since the snapshot."""
        with self.lock:
            if self.generations.get(stream) != generation or stream not in self.positions:
                return False
            if row.stream_sequence <= self.positions[stream]:
                return True
            if self.close_code is not None:
                return False
            # Reads run contiguously up to a committed head (D1), so a gap means a retention purge removed rows this
            # connection still needed: resync rather than skip them silently (RT-1, RT-3; P10b).
            if len(self.pending) >= QUEUE_SIZE or row.stream_sequence != self.positions[stream] + 1:
                overflow = True
            else:
                overflow = False
                self.pending.append(row)
                self.positions[stream] = row.stream_sequence
        if overflow:
            self.close(CLOSE_RESYNC)  # never silently drop an authorized event (M2c, P10b)
            return False
        self.loop.call_soon_threadsafe(self.ready.set)
        return True

    def follows(self, servers: set[str]) -> bool:
        with self.lock:
            return any(s in servers for s in self.servers.values())

    def take(self) -> list[Any]:
        with self.lock:
            rows = list(self.pending)
            self.pending.clear()
        return rows


class Hub:
    def __init__(self, engine: Engine, clock) -> None:  # noqa: ANN001
        """``clock`` returns the current clock, so a test may replace the application's clock after startup."""
        self.engine = engine
        self.clock = clock
        self.connections: set[Connection] = set()
        # Session identifiers a password change replaced, each with the number of ticks it has gone unneeded.
        self.renewed: dict[str, int] = {}
        self._renewed_lock = threading.Lock()  # request threads add labels while the dispatcher thread ages them
        self._wake: asyncio.Event | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task | None = None
        self._heads: dict[tuple[str, str], int] = {}
        self._force_full = False
        self._failures = 0
        self.waits = 0  # wake-up waits entered; tests wait on ``waited`` instead of sleeping
        self.waited = threading.Condition()

    # Life cycle -----------------------------------------------------------------------------------------------
    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    def notify(self) -> None:
        """Called after a commit, from any thread: wake the dispatcher early (P7)."""
        if self._loop and self._wake:
            self._loop.call_soon_threadsafe(self._wake.set)

    def session_renewed(self, session_id: str) -> None:
        with self._renewed_lock:
            self.renewed[session_id] = 0
        self.notify()

    # The loop ---------------------------------------------------------------------------------------------------
    async def _run(self) -> None:
        last_revalidation = asyncio.get_running_loop().time()
        while True:
            with self.waited:
                self.waits += 1
                self.waited.notify_all()
            try:
                await asyncio.wait_for(self._wake.wait(), SAFETY_NET_SECONDS)  # type: ignore[union-attr]
            except TimeoutError:
                pass
            self._wake.clear()  # type: ignore[union-attr]
            if not self.connections:
                continue
            now = asyncio.get_running_loop().time()
            full = now - last_revalidation >= REVALIDATE_SECONDS or self._force_full
            self._force_full = False
            if full:
                last_revalidation = now
            try:
                await asyncio.to_thread(self._tick, full)
                self._failures = 0
            except Exception as exc:  # noqa: BLE001 - the next tick retries; delivery is at-least-once (P8)
                self._failures += 1
                if self._failures & (self._failures - 1) == 0:  # the 1st, 2nd, 4th, … failure: bounded logging
                    log.error("dispatcher tick failed (%s); %d in a row", type(exc).__name__, self._failures)
                await asyncio.sleep(SAFETY_NET_SECONDS)

    def _tick(self, full: bool) -> None:
        connections = list(self.connections)
        self._check_sessions(connections, full)
        live = [c for c in connections if c.close_code is None]
        snapshots = {c: c.snapshot() for c in live}
        wanted: dict[tuple[str, str], list[Connection]] = defaultdict(list)
        for c, snap in snapshots.items():
            for stream in snap:
                wanted[stream].append(c)
        with self.engine.connect() as db:
            self._control_moves(db, live)
            if not wanted:
                return
            heads = {(r.kind, r.id): r.last_sequence for r in db.execute(text(
                "SELECT s.kind, s.id, s.last_sequence FROM streams s JOIN unnest(CAST(:kinds AS text[]),"
                " CAST(:ids AS text[])) AS w(kind, id) ON s.kind = w.kind AND s.id = w.id"),
                {"kinds": [k for k, _ in wanted], "ids": [i for _, i in wanted]})}
            for stream, subscribers in wanted.items():
                head = heads.get(stream, 0)
                low = min(snapshots[c][stream][0] for c in subscribers)
                if head <= low:
                    continue
                rows = db.execute(text(
                    "SELECT id, instance, stream_kind, stream_id, stream_sequence, event_type, event_version,"
                    " occurred_at, actor_account_id, subject, payload FROM events WHERE stream_kind = :k"
                    " AND stream_id = :i AND stream_sequence > :low AND stream_sequence <= :head"
                    " ORDER BY stream_sequence"), {"k": stream[0], "i": stream[1], "low": low, "head": head}).all()
                for c in subscribers:
                    generation = snapshots[c][stream][1]
                    for row in rows:
                        if not c.offer_at(stream, generation, row):
                            break

    def _control_moves(self, db, live: list[Connection]) -> None:  # noqa: ANN001
        """P18: when a server's control stream moves, every connection following that server re-checks its
        subscriptions, so lost access ends the stream even if no further event arrives on it."""
        heads = dict(db.execute(text("SELECT id, last_sequence FROM streams WHERE kind = 'server'")).all())
        moved = {s for s, h in heads.items() if self._heads.get(("server", s), h) != h}
        self._heads.update({("server", s): h for s, h in heads.items()})
        if not moved:
            return
        for c in live:
            if c.follows(moved):
                c.recheck = True
                self.loop_call(c.ready.set)

    def loop_call(self, fn) -> None:  # noqa: ANN001
        self._loop.call_soon_threadsafe(fn)  # type: ignore[union-attr]

    def _check_sessions(self, connections: list[Connection], full: bool) -> None:
        ids = [c.session_id for c in connections if c.close_code is None]
        if not ids:
            return
        with self.engine.connect() as db:
            if full:  # also catch expiry and an unusable account (WS-8, A23a), on the injected clock (P19)
                live = set(db.execute(text(
                    "SELECT s.id FROM sessions s JOIN accounts a ON a.id = s.account_id WHERE s.id = ANY(:ids)"
                    " AND s.absolute_deadline > :now AND s.last_used_at + :idle > :now"
                    " AND a.state = 'active' AND NOT a.restore_locked"),
                    {"ids": ids, "now": self.clock().now(), "idle": IDLE_TIMEOUT}).scalars())
            else:
                live = set(db.execute(text("SELECT id FROM sessions WHERE id = ANY(:ids)"), {"ids": ids}).scalars())
        for c in connections:
            if c.close_code is None and c.session_id not in live:
                c.close(CLOSE_SESSION_RENEWED if c.session_id in self.renewed else CLOSE_SESSION_ENDED)
        # Forget labels nobody can still need. A label may be set just before a socket for its session joins the
        # snapshot, so one goes only after two ticks without an open socket or a live session to use it.
        keep = {c.session_id for c in connections if c.close_code is None} | live
        with self._renewed_lock:
            for s in list(self.renewed):
                if s in keep:
                    self.renewed[s] = 0
                elif self.renewed[s] >= 1:
                    del self.renewed[s]
                else:
                    self.renewed[s] += 1

    def forget_renewal(self, session_id: str) -> None:
        with self._renewed_lock:
            self.renewed.pop(session_id, None)

    def revalidate_now(self) -> None:
        """For tests and operators: run the 30-second revalidation on the next tick."""
        self._force_full = True
