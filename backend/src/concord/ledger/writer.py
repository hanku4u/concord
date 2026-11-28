"""The ledger writer: one writer at a time, in ADR 0021's order (`06` P53, P56).

``write`` takes an open transaction that has already done (and authorized) the ledgered action's database work, and:

1. takes the next sequence and records it, with the new entry's digest, as the database's anchor (same transaction);
2. appends the entry and waits for the durable acknowledgement;
3. commits;
4. appends a commit marker.

If anything fails before the commit returns, the transaction is rolled back (so the rollback is certain) and a
cancellation is appended. If the commit itself fails, the outcome is unknown: the writer keeps the lock and reads
the anchor on a fresh connection, appending the marker or the cancellation it finds. If even that read fails, the
writer stops; the backend must stop too, and startup reconciliation resolves the entry.

``faults`` lets tests stop a write at a named point to simulate a crash.
"""

from __future__ import annotations

import errno
import fcntl
import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Connection, text

from concord.clock import Clock
from concord.errors import DomainError
from concord.ledger.entry import Entry, LedgerAction, timestamp
from concord.ledger.state import LedgerState, analyze
from concord.ledger.storage import LedgerCorrupt, LedgerStorage, LedgerStorageError

LOCK_FILE = ".writer.lock"


class LedgerWriterStopped(Exception):
    """The commit outcome could not be established; no further ledgered write may run in this process."""


def unavailable() -> DomainError:
    return DomainError.named("DeletionLedgerUnavailable")


class LedgerWriter:
    def __init__(self, storage: LedgerStorage, lock_dir: Path, clock: Clock, *, lock_timeout: float = 5.0,
                 faults: dict[str, Callable[[], None]] | None = None) -> None:
        self.storage = storage
        self.lock_path = lock_dir / LOCK_FILE
        self.clock = clock
        self.lock_timeout = lock_timeout
        self.faults = faults or {}
        self.stopped = False

    def _fault(self, point: str) -> None:
        if point in self.faults:
            self.faults[point]()

    @contextmanager
    def lock(self) -> Iterator[None]:
        """The exclusive OS lock every ledger writer shares (P56), with a bounded wait."""
        try:
            # flock needs no write access, so the ledger operator account can share a lock file the backend created.
            fd = os.open(self.lock_path, os.O_RDONLY | os.O_CREAT, 0o640)
        except OSError:
            raise unavailable() from None
        try:
            deadline = time.monotonic() + self.lock_timeout
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EAGAIN, errno.EACCES) or time.monotonic() >= deadline:
                        raise unavailable() from None
                    time.sleep(0.01)
            try:
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def state(self) -> LedgerState:
        """The ledger's state. A corrupt entry raises ``LedgerCorrupt``; unreadable storage is unavailable."""
        try:
            return analyze(list(self.storage.entries()))
        except LedgerCorrupt:
            raise
        except (OSError, LedgerStorageError, ValueError):
            raise unavailable() from None

    def _next(self, state: LedgerState, **fields: object) -> Entry:
        now = timestamp(self.clock.now())
        # Keep segment days monotonic even if the clock steps back.
        last_time = state.entries[-1].time if state.entries else now
        return Entry(seq=state.head_seq + 1, time=max(now, last_time), prev=state.head_digest,
                     **fields)  # type: ignore[arg-type]

    def _append(self, entry: Entry) -> None:
        try:
            self.storage.append(entry)
        except LedgerStorageError:
            raise unavailable() from None

    def write(self, connection: Connection, action: LedgerAction | None, targets: dict[str, str] | None = None,
              deleter: str | None = None, *, genesis: bool = False) -> Entry:
        """Append a ledgered action (or the genesis entry) and commit ``connection``'s transaction with it."""
        if self.stopped:
            raise LedgerWriterStopped("the ledger writer stopped after an unknown commit outcome")
        with self.lock():
            state = self.state()  # re-read the tail under the lock: another writer may have appended
            if state.pending is not None:
                raise unavailable()  # an unresolved entry: startup reconciliation must run first
            if genesis:
                if not state.is_empty and state.committed:
                    raise unavailable()
                entry = self._next(state, kind="genesis")
            else:
                entry = self._next(state, kind="action", action=action.value if action else None,
                                   targets=dict(targets or {}), deleter=deleter)
            try:
                connection.execute(text("UPDATE ledger_anchor SET sequence = :s, digest = :d WHERE id = 1"),
                                   {"s": entry.seq, "d": entry.digest})
                self._fault("after_anchor")
            except Exception:
                connection.rollback()
                raise
            try:
                self._append(entry)
            except DomainError:
                connection.rollback()
                raise
            try:
                self._fault("after_append")
            except Exception:
                connection.rollback()
                self._resolve(entry, committed=False)
                raise
            try:
                connection.commit()
            except Exception:
                # The outcome is unknown, so the caller is told the action failed even if the re-read finds it
                # committed: the ledger and the database then agree, and a retry of a deletion is harmless.
                self._resolve(entry, committed=self._read_outcome(connection, entry))
                raise
            self._fault("after_commit")
            # If this marker cannot be appended, the action has committed but the entry stays pending; the raised
            # DeletionLedgerUnavailable stops further ledgered writes until startup appends the marker.
            self._resolve(entry, committed=True)
            return entry

    def cancel_interrupted_setup(self, connection: Connection) -> bool:
        """Cancel a genesis entry an interrupted setup left pending (ADR 0021). Returns whether one was cancelled.

        Only when the database has no anchor and the ledger has no committed entry; anything else is not an
        interrupted setup and is left for startup reconciliation or ``concord restore``.
        """
        with self.lock():
            anchor = connection.execute(text("SELECT sequence FROM ledger_anchor WHERE id = 1")).scalar_one()
            connection.rollback()
            state = self.state()
            pending = state.pending
            if pending is None or pending.kind != "genesis" or anchor is not None or state.committed:
                return False
            self._resolve(pending, committed=False)
            return True

    def _read_outcome(self, connection: Connection, entry: Entry) -> bool:
        try:
            with connection.engine.connect() as fresh:
                recorded = fresh.execute(text("SELECT sequence FROM ledger_anchor WHERE id = 1")).scalar_one()
        except Exception:
            self.stopped = True
            raise LedgerWriterStopped("cannot read the commit outcome; the backend must stop") from None
        return recorded == entry.seq

    def _resolve(self, entry: Entry, *, committed: bool) -> None:
        marker = self._next(self.state(), kind="commit" if committed else "cancel", ref=entry.seq)
        self._append(marker)
