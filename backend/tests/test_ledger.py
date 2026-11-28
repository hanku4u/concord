"""`06` stage 4: the deletion-ledger writer (T15, T27, T44, T47, T48)."""

from __future__ import annotations

import os
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import sqlalchemy
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.app import DeletionLedgerUnavailable, create_app
from concord.clock import FixedClock
from concord.db.engine import make_engine
from concord.errors import DomainError
from concord.ids import new_id
from concord.ledger.entry import LedgerAction
from concord.ledger.prune import prune
from concord.ledger.startup import FLAG_FILE, Mode, check
from concord.ledger.state import analyze
from concord.ledger.storage import FileLedgerStorage, LedgerStorageError, ObjectLedgerStorage
from concord.ledger.writer import LedgerWriter, LedgerWriterStopped

pytestmark = pytest.mark.db

START = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


class SimulatedCrash(BaseException):
    """Stops a write without running any handler, like a killed process."""


def crash() -> None:
    raise SimulatedCrash


@pytest.fixture
def env(migrated):
    ledger_dir = migrated.settings.ledger.path
    clock = FixedClock(START)
    engine = make_engine(migrated.settings.database, "runtime")
    admin = make_engine(migrated.settings.database, "migration")
    yield migrated, ledger_dir, clock, engine, admin
    engine.dispose()
    admin.dispose()


def at(clock: FixedClock, moment: datetime) -> None:
    clock.advance(moment - clock.now())


def ledger_bytes(ledger_dir: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted(ledger_dir.glob("*.jsonl"))}


def writer_for(ledger_dir: Path, clock: FixedClock, **kw) -> LedgerWriter:
    return LedgerWriter(FileLedgerStorage(ledger_dir), ledger_dir, clock, **kw)


def anchor(engine) -> int | None:
    with engine.connect() as c:
        return c.execute(text("SELECT sequence FROM ledger_anchor WHERE id = 1")).scalar_one()


def setup_genesis(writer: LedgerWriter, engine) -> None:
    with engine.connect() as c:
        writer.write(c, None, genesis=True)


def ledger_action(writer: LedgerWriter, engine, **kw):  # noqa: ANN201
    with engine.connect() as c:
        return writer.write(c, LedgerAction.MESSAGE_DELETE, {"message": new_id()}, "author", **kw)


def kinds(ledger_dir: Path) -> list[tuple[int, str, int | None]]:
    return [(e.seq, e.kind, e.ref) for e in FileLedgerStorage(ledger_dir).entries()]


def start(writer: LedgerWriter, engine, ledger_dir: Path):  # noqa: ANN201
    with engine.connect() as c:
        return check(writer, c, ledger_dir)


# T44 — write-before-commit, cancellation, and the crash cases.
def test_t44_committed_write_records_anchor_entry_and_marker(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    entry = ledger_action(writer, engine)
    assert kinds(ledger_dir) == [(1, "genesis", None), (2, "commit", 1), (3, "action", None), (4, "commit", 3)]
    assert anchor(engine) == entry.seq == 3
    assert analyze(list(FileLedgerStorage(ledger_dir).entries())).chain_ok


def test_t44_failed_append_fails_the_action_and_changes_nothing(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)

    def refuse(entry):  # noqa: ANN001, ANN202
        raise LedgerStorageError("disk full")

    writer.storage.append = refuse  # type: ignore[method-assign]
    with pytest.raises(DomainError) as info:
        ledger_action(writer, engine)
    assert info.value.domain_error == "DeletionLedgerUnavailable"
    assert anchor(engine) == 1 and len(kinds(ledger_dir)) == 2


def fail() -> None:
    raise RuntimeError("the database reported a rollback")


def test_t44_failure_after_append_is_cancelled(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    writer.faults = {"after_append": fail}
    with pytest.raises(RuntimeError):
        ledger_action(writer, engine)
    assert kinds(ledger_dir)[-2:] == [(3, "action", None), (4, "cancel", 3)]
    assert anchor(engine) == 1


def test_t44_crash_after_append_reconciles_to_cancel(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    setup_genesis(writer_for(ledger_dir, clock), engine)
    with pytest.raises(SimulatedCrash):
        ledger_action(writer_for(ledger_dir, clock, faults={"after_append": crash}), engine)
    assert kinds(ledger_dir)[-1] == (3, "action", None)  # pending
    result = start(writer_for(ledger_dir, clock), engine, ledger_dir)
    assert result.mode == Mode.READY
    assert kinds(ledger_dir)[-1] == (4, "cancel", 3)


def test_t44_crash_after_commit_reconciles_to_commit(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    setup_genesis(writer_for(ledger_dir, clock), engine)
    with pytest.raises(SimulatedCrash):
        ledger_action(writer_for(ledger_dir, clock, faults={"after_commit": crash}), engine)
    assert anchor(engine) == 3
    result = start(writer_for(ledger_dir, clock), engine, ledger_dir)
    assert result.mode == Mode.READY
    assert kinds(ledger_dir)[-1] == (4, "commit", 3)


@pytest.mark.parametrize("committed", [True, False])
def test_t44_unknown_commit_outcome_is_read_from_the_database(env, committed: bool) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    with engine.connect() as c:
        real_commit = c.commit

        def flaky_commit() -> None:
            if committed:
                real_commit()
            else:
                c.rollback()
            raise sqlalchemy.exc.OperationalError("COMMIT", {}, Exception("connection lost"))

        c.commit = flaky_commit  # type: ignore[method-assign]
        with pytest.raises(sqlalchemy.exc.OperationalError):
            writer.write(c, LedgerAction.CHANNEL_DELETE, {"channel": new_id()})
    assert kinds(ledger_dir)[-1] == (4, "commit" if committed else "cancel", 3)
    assert not writer.stopped


def test_t44_a_pending_entry_blocks_further_writes_until_reconciled(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    setup_genesis(writer_for(ledger_dir, clock), engine)
    with pytest.raises(SimulatedCrash):
        ledger_action(writer_for(ledger_dir, clock, faults={"after_append": crash}), engine)
    with pytest.raises(DomainError):
        ledger_action(writer_for(ledger_dir, clock), engine)


# T47 — restore-required mode at every start.
def test_t47_fresh_deployment_needs_setup_not_restore(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    assert start(writer_for(ledger_dir, clock), engine, ledger_dir).mode == Mode.SETUP_REQUIRED
    assert ledger_bytes(ledger_dir) == {}


def test_t47_interrupted_setup_is_setup_required(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    with pytest.raises(SimulatedCrash):
        with engine.connect() as c:
            writer_for(ledger_dir, clock, faults={"after_append": crash}).write(c, None, genesis=True)
    result = start(writer_for(ledger_dir, clock), engine, ledger_dir)
    assert result.mode == Mode.SETUP_REQUIRED and result.interrupted_setup


@pytest.mark.parametrize("history", ["cancelled_then_pending", "cancelled_only"])
def test_t47_repeated_interrupted_setup_is_still_setup_required(env, history: str) -> None:
    _, ledger_dir, clock, engine, _ = env
    with pytest.raises(SimulatedCrash), engine.connect() as c:
        writer_for(ledger_dir, clock, faults={"after_append": crash}).write(c, None, genesis=True)
    w = writer_for(ledger_dir, clock)
    with w.lock():
        w._resolve(w.state().pending, committed=False)  # the next setup cancels the pending genesis entry
    if history == "cancelled_then_pending":
        with pytest.raises(SimulatedCrash), engine.connect() as c:
            writer_for(ledger_dir, clock, faults={"after_append": crash}).write(c, None, genesis=True)
    before = ledger_bytes(ledger_dir)
    result = start(writer_for(ledger_dir, clock), engine, ledger_dir)
    assert result.mode == Mode.SETUP_REQUIRED and result.interrupted_setup
    assert ledger_bytes(ledger_dir) == before  # appends nothing


def test_t47_a_torn_entry_requires_restore(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    setup_genesis(writer_for(ledger_dir, clock), engine)
    segment = next(ledger_dir.glob("*.jsonl"))
    with segment.open("ab") as f:
        f.write(b'{"seq": 3, "ti')
    result = start(writer_for(ledger_dir, clock), engine, ledger_dir)
    assert result.mode == Mode.RESTORE_REQUIRED and "decoded" in result.reason


def test_t47_ledger_ahead_of_database_requires_restore(env) -> None:
    _, ledger_dir, clock, engine, admin = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    genesis_digest = FileLedgerStorage(ledger_dir).segment_entries(START.date().isoformat())[0].digest
    ledger_action(writer, engine)
    with admin.begin() as c:  # as a manual pg_restore of a backup taken right after setup would leave it
        c.execute(text("UPDATE ledger_anchor SET sequence = 1, digest = :d"), {"d": genesis_digest})
    before = ledger_bytes(ledger_dir)
    result = start(writer, engine, ledger_dir)
    assert ledger_bytes(ledger_dir) == before  # no reconciliation cancels any entry
    assert result.mode == Mode.RESTORE_REQUIRED and "after the database's anchor" in result.reason


def test_t47_flags_empty_ledger_and_foreign_anchor_require_restore(env) -> None:
    _, ledger_dir, clock, engine, admin = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    assert start(writer, engine, ledger_dir).mode == Mode.READY
    (ledger_dir / FLAG_FILE).write_text("")
    assert start(writer, engine, ledger_dir).mode == Mode.RESTORE_REQUIRED
    (ledger_dir / FLAG_FILE).unlink()
    with admin.begin() as c:
        c.execute(text("UPDATE deployment_state SET restore_in_progress = true"))
    assert start(writer, engine, ledger_dir).mode == Mode.RESTORE_REQUIRED
    with admin.begin() as c:
        c.execute(text("UPDATE deployment_state SET restore_in_progress = false"))
        c.execute(text("UPDATE ledger_anchor SET digest = :d"), {"d": "f" * 64})
    assert start(writer, engine, ledger_dir).mode == Mode.RESTORE_REQUIRED
    empty = ledger_dir.parent / "empty-ledger"
    empty.mkdir()
    assert start(writer_for(empty, clock), engine, empty).mode == Mode.RESTORE_REQUIRED


def test_t47_backend_answers_restore_required(env) -> None:
    config, ledger_dir, clock, engine, admin = env
    setup_genesis(writer_for(ledger_dir, clock), engine)
    with admin.begin() as c:
        c.execute(text("UPDATE deployment_state SET restore_in_progress = true"))
    with TestClient(create_app(config)) as client:
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 503 and response.json()["domain_error"] == "RestoreRequired"


def test_missing_ledger_location_refuses_startup(env) -> None:
    config, ledger_dir, *_ = env
    os.rmdir(ledger_dir)
    with pytest.raises(DeletionLedgerUnavailable):
        with TestClient(create_app(config)):
            pass


def test_runtime_role_cannot_clear_the_restore_flag(env) -> None:
    _, _, _, engine, _ = env
    with engine.connect() as c, pytest.raises(sqlalchemy.exc.ProgrammingError):
        c.execute(text("UPDATE deployment_state SET restore_in_progress = false"))


# T48 — the backend and a CLI writer share one lock; sequences stay contiguous.
def test_t48_concurrent_writers_are_serialized(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    setup_genesis(writer_for(ledger_dir, clock), engine)
    backend, cli = writer_for(ledger_dir, clock), writer_for(ledger_dir, clock)
    errors: list[BaseException] = []

    def run(writer: LedgerWriter) -> None:
        try:
            for _ in range(10):
                ledger_action(writer, engine)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=run, args=(w,)) for w in (backend, cli)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    state = analyze(list(FileLedgerStorage(ledger_dir).entries()))
    assert [e.seq for e in state.entries] == list(range(1, 43))
    assert state.chain_ok and state.pending is None and len(state.committed) == 21
    assert anchor(engine) == max(state.committed)


def test_t48_lock_wait_is_bounded(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    setup_genesis(writer_for(ledger_dir, clock), engine)
    before = ledger_bytes(ledger_dir)
    holder, waiter = writer_for(ledger_dir, clock), writer_for(ledger_dir, clock, lock_timeout=0.05)
    with holder.lock(), pytest.raises(DomainError) as info:
        ledger_action(waiter, engine)
    assert info.value.domain_error == "DeletionLedgerUnavailable"
    assert ledger_bytes(ledger_dir) == before and anchor(engine) == 1


# T15 — prune keeps every anchor a retained backup could carry.
def test_t15_prune_keeps_the_newest_entry_older_than_the_cutoff(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    at(clock, START - timedelta(days=99))
    setup_genesis(writer, engine)
    for age in (98, 96):
        at(clock, START - timedelta(days=age))
        ledger_action(writer, engine)
    at(clock, START)
    before = ledger_bytes(ledger_dir)
    removed = prune(writer, START - timedelta(days=97), lambda: anchor(engine))
    assert removed == [(START - timedelta(days=99)).date().isoformat()]
    assert sorted(FileLedgerStorage(ledger_dir).segments()) == [
        (START - timedelta(days=98)).date().isoformat(), (START - timedelta(days=96)).date().isoformat()]
    assert analyze(list(FileLedgerStorage(ledger_dir).entries())).chain_ok
    after = ledger_bytes(ledger_dir)
    assert all(after[name] == before[name] for name in after)  # no remaining segment is edited


def test_t15_prune_is_logged(env, caplog: pytest.LogCaptureFixture) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    at(clock, START - timedelta(days=99))
    setup_genesis(writer, engine)
    at(clock, START)
    ledger_action(writer, engine)
    with caplog.at_level("INFO", logger="concord.ledger"):
        prune(writer, START - timedelta(days=97), lambda: anchor(engine))
    assert "ledger prune removed" in caplog.text


def test_t15_a_segment_holding_the_database_anchor_is_never_removed(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    at(clock, START - timedelta(days=99))
    setup_genesis(writer, engine)
    at(clock, START - timedelta(days=98))
    ledger_action(writer, engine)
    # The database was restored to the genesis anchor; the newest old entry is the day-98 action.
    assert prune(writer, START - timedelta(days=97), lambda: 1) == []


def test_t15_a_commit_marker_past_midnight_does_not_strand_its_action(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    at(clock, START - timedelta(days=100))
    setup_genesis(writer, engine)
    midnight = datetime(2026, 8, 22, tzinfo=UTC)  # after genesis (08-20), before the cutoff (08-23)
    at(clock, midnight - timedelta(seconds=1))
    real_resolve = writer._resolve

    def late_marker(entry, *, committed):  # noqa: ANN001, ANN202
        at(clock, midnight + timedelta(seconds=1))
        real_resolve(entry, committed=committed)

    writer._resolve = late_marker  # type: ignore[method-assign]
    action = ledger_action(writer, engine)
    writer._resolve = real_resolve  # type: ignore[method-assign]
    at(clock, START)
    ledger_action(writer, engine)
    prune(writer, START - timedelta(days=97), lambda: anchor(engine))
    kept = writer.state()
    assert kept.entry(action.seq) is not None  # a backup anchored at the action still verifies


def test_t15_quiet_period_keeps_the_last_anchor(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    at(clock, START - timedelta(days=120))
    setup_genesis(writer, engine)
    at(clock, START - timedelta(days=5))
    ledger_action(writer, engine)
    removed = prune(writer, START - timedelta(days=97), lambda: 1)  # an old backup's anchor is the genesis entry
    assert removed == []


# T27 — the ledger survives the database and its backups, and its storage only appends.
def test_t27_file_storage_only_ever_appends(env, monkeypatch: pytest.MonkeyPatch) -> None:
    _, ledger_dir, clock, engine, _ = env
    flags: list[int] = []
    real_open = os.open

    def recording_open(path, flag, *args):  # noqa: ANN001, ANN202
        if str(path).endswith(".jsonl"):
            flags.append(flag)
        return real_open(path, flag, *args)

    monkeypatch.setattr(os, "open", recording_open)
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    ledger_action(writer, engine)
    assert flags and all(f & os.O_APPEND and not f & os.O_TRUNC for f in flags)
    assert not any(hasattr(FileLedgerStorage, name) for name in ("rewrite", "truncate", "replace"))
    # `remove_segment` exists for `concord ledger prune` only; the backend's OS user is refused deletion by the
    # append-only attribute or write-once retention on the storage (P53 "Protection"), not by this adapter.


def test_t27_entries_survive_replacing_the_database(env, pg_server) -> None:
    config, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    target = new_id()
    with engine.connect() as c:
        writer.write(c, LedgerAction.MESSAGE_DELETE, {"message": target}, "administrator")
    with pg_server.admin() as admin:
        admin.execute(f'DROP DATABASE "{config.settings.database.url.rsplit("/", 1)[1]}" WITH (FORCE)')
    found = [e for e in FileLedgerStorage(ledger_dir).entries() if e.kind == "action"]
    assert found[0].targets == {"message": target} and found[0].deleter == "administrator"


class FakeObjectClient:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put_if_absent(self, key: str, data: bytes) -> bool:
        if key in self.objects:
            return False
        self.objects[key] = data
        return True

    def get(self, key: str) -> bytes:
        return self.objects[key]

    def list(self, prefix: str = "") -> list[str]:
        return [k for k in self.objects if k.startswith(prefix)]

    def delete(self, key: str) -> None:
        del self.objects[key]


def test_t27_object_variant_is_create_only(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    storage = ObjectLedgerStorage(FakeObjectClient())
    writer = LedgerWriter(storage, ledger_dir, clock)
    with engine.connect() as c:
        writer.write(c, None, genesis=True)
    ledger_action(writer, engine)
    entries = list(storage.entries())
    assert [e.kind for e in entries] == ["genesis", "commit", "action", "commit"]
    with pytest.raises(LedgerStorageError):
        storage.append(entries[0])  # an existing key is never overwritten


def test_t44_unreachable_database_after_commit_failure_stops_the_writer(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    with engine.connect() as c:
        def lost() -> None:
            raise sqlalchemy.exc.OperationalError("COMMIT", {}, Exception("connection lost"))

        c.commit = lost  # type: ignore[method-assign]
        def unreachable() -> None:
            raise sqlalchemy.exc.OperationalError("connect", {}, Exception("database unreachable"))

        c.engine.connect = unreachable  # type: ignore[method-assign]
        with pytest.raises(LedgerWriterStopped):
            writer.write(c, LedgerAction.MESSAGE_DELETE, {"message": new_id()}, "author")
    assert kinds(ledger_dir)[-1] == (3, "action", None)  # left pending: no marker, no cancellation
    del engine.connect  # the outage ends (the patch was on the shared engine instance)
    assert writer.stopped
    with pytest.raises(LedgerWriterStopped):
        ledger_action(writer, engine)  # this process admits no further ledgered write
    # The next start resolves it by the recorded sequence (here the rollback left the genesis anchor).
    assert start(writer_for(ledger_dir, clock), engine, ledger_dir).mode == Mode.READY
    assert kinds(ledger_dir)[-1] == (4, "cancel", 3)


def test_t44_a_late_cancellation_for_a_committed_entry_is_ignored(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    writer = writer_for(ledger_dir, clock)
    setup_genesis(writer, engine)
    entry = ledger_action(writer, engine)
    state = writer.state()
    late = writer._next(state, kind="cancel", ref=entry.seq)
    FileLedgerStorage(ledger_dir).append(late)
    after = writer.state()
    assert entry.seq in after.committed and entry.seq not in after.cancelled and after.pending is None

