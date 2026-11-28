"""The ledger check every start runs (ADR 0021; `06` P53 "Reconciliation at startup", P55).

The outcome is one of:

- ``READY``: the database's anchor is the ledger's committed head.
- ``SETUP_REQUIRED``: a fresh deployment (empty ledger, no anchor), or an interrupted setup: no anchor and no
  committed entry, only genesis entries each pending or cancelled (ADR 0021). Registration answers ``SetupRequired``;
  ``concord setup`` cancels any pending genesis entry and starts again.
- ``RESTORE_REQUIRED``: a restore-in-progress flag is set, the chain is broken or an entry cannot be decoded, the
  ledger is ahead of the database, the anchor is not in the ledger, the database has an anchor and the ledger is
  empty, or a pending entry cannot be reconciled. User traffic answers ``503 RestoreRequired`` until ``concord
  restore`` succeeds.

A pending entry is reconciled only when the anchor is that entry or the committed entry just before it: the database
decides whether it committed, never whether a target still exists.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from sqlalchemy import Connection, text

from concord.ledger.state import LedgerState
from concord.ledger.storage import LedgerCorrupt
from concord.ledger.writer import LedgerWriter

FLAG_FILE = "restore-in-progress"


class Mode(StrEnum):
    READY = "ready"
    SETUP_REQUIRED = "setup_required"
    RESTORE_REQUIRED = "restore_required"


@dataclass(frozen=True)
class StartupResult:
    mode: Mode
    reason: str
    interrupted_setup: bool = False


def _anchor(connection: Connection) -> tuple[int | None, str | None, bool]:
    row = connection.execute(text(
        "SELECT a.sequence, a.digest, s.restore_in_progress FROM ledger_anchor a, deployment_state s"
        " WHERE a.id = 1 AND s.id = 1")).one()
    return row.sequence, row.digest, row.restore_in_progress


def _last_committed_subject_before(state: LedgerState, seq: int):  # noqa: ANN202
    subjects = [e for e in state.entries
                if e.kind in ("genesis", "action") and e.seq < seq and e.seq in state.committed]
    return subjects[-1] if subjects else None


def check(writer: LedgerWriter, connection: Connection, ledger_dir: Path) -> StartupResult:
    writer.storage.check_available()
    with writer.lock():
        # Read the anchor under the lock: a CLI writer may commit while this start waits for it.
        anchor_seq, anchor_digest, db_flag = _anchor(connection)
        connection.rollback()
        if db_flag or (ledger_dir / FLAG_FILE).exists():
            return StartupResult(Mode.RESTORE_REQUIRED, "a restore-in-progress flag is set")
        try:
            state = writer.state()
        except LedgerCorrupt:
            return StartupResult(Mode.RESTORE_REQUIRED, "a ledger entry cannot be decoded")
        if not state.chain_ok:
            return StartupResult(Mode.RESTORE_REQUIRED, "the ledger's hash chain is broken")
        if state.is_empty:
            if anchor_seq is None:
                return StartupResult(Mode.SETUP_REQUIRED, "setup has not run")
            return StartupResult(Mode.RESTORE_REQUIRED, "the database has an anchor and the ledger is empty")
        if anchor_seq is None and not state.committed and all(e.kind != "action" for e in state.entries):
            return StartupResult(Mode.SETUP_REQUIRED, "setup was interrupted", interrupted_setup=True)
        pending = state.pending
        if pending is not None:
            before = _last_committed_subject_before(state, pending.seq)
            if anchor_seq == pending.seq and anchor_digest == pending.digest:
                writer._resolve(pending, committed=True)
            elif before is not None and anchor_seq == before.seq and anchor_digest == before.digest:
                writer._resolve(pending, committed=False)
            else:
                return StartupResult(Mode.RESTORE_REQUIRED, "a pending ledger entry cannot be reconciled")
            state = writer.state()

    if anchor_seq is None:
        return StartupResult(Mode.RESTORE_REQUIRED, "the ledger has history but the database has no anchor")
    anchored = state.entry(anchor_seq)
    if anchored is None or anchored.digest != anchor_digest or anchor_seq not in state.committed:
        return StartupResult(Mode.RESTORE_REQUIRED, "the database's anchor is not in the ledger")
    if state.committed_after(anchor_seq):
        return StartupResult(Mode.RESTORE_REQUIRED, "the ledger holds committed entries after the database's anchor")
    return StartupResult(Mode.READY, "the database's anchor is the ledger's committed head")
