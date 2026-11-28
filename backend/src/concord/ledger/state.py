"""Reading the ledger's state: committed, cancelled, and pending entries, the head, and the chain (`06` P53, P54)."""

from __future__ import annotations

from dataclasses import dataclass

from concord.ledger.entry import GENESIS_PREV, Entry


@dataclass(frozen=True)
class LedgerState:
    entries: tuple[Entry, ...]
    committed: frozenset[int]
    cancelled: frozenset[int]
    pending: Entry | None
    head_seq: int
    head_digest: str
    chain_ok: bool

    def entry(self, seq: int) -> Entry | None:
        return next((e for e in self.entries if e.seq == seq), None)

    @property
    def is_empty(self) -> bool:
        return not self.entries

    def committed_after(self, seq: int) -> list[Entry]:
        return [e for e in self.entries if e.kind in ("genesis", "action") and e.seq > seq and e.seq in self.committed]


def analyze(entries: list[Entry]) -> LedgerState:
    committed: set[int] = set()
    cancelled: set[int] = set()
    subjects: set[int] = set()
    chain_ok = True
    prev = None
    for index, entry in enumerate(entries):
        if index == 0:
            # After a prune the oldest retained entry's predecessor is gone; the chain is checked from here.
            prev = entry.prev if entry.kind != "genesis" else GENESIS_PREV
        if entry.prev != prev:
            chain_ok = False
        prev = entry.digest
        if entry.kind in ("genesis", "action"):
            subjects.add(entry.seq)
        elif entry.kind == "commit" and entry.ref in subjects and entry.ref not in cancelled:
            committed.add(entry.ref)  # type: ignore[arg-type]
        elif entry.kind == "cancel" and entry.ref in subjects and entry.ref not in committed:
            cancelled.add(entry.ref)  # type: ignore[arg-type]
    unresolved = [e for e in entries if e.kind in ("genesis", "action") and e.seq not in committed | cancelled]
    pending = unresolved[-1] if unresolved and unresolved[-1] is _last_subject(entries) else None
    if len(unresolved) > (1 if pending else 0):
        chain_ok = False  # writes are serialized, so only the newest subject may be unresolved
    head = entries[-1] if entries else None
    return LedgerState(
        entries=tuple(entries),
        committed=frozenset(committed),
        cancelled=frozenset(cancelled),
        pending=pending,
        head_seq=head.seq if head else 0,
        head_digest=head.digest if head else GENESIS_PREV,
        chain_ok=chain_ok,
    )


def _last_subject(entries: list[Entry]) -> Entry | None:
    subjects = [e for e in entries if e.kind in ("genesis", "action")]
    return subjects[-1] if subjects else None
