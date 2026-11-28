"""``concord ledger prune`` (`06` P53 "Retention and prune"; ADR 0021).

Keeps the newest committed genesis or action entry older than the cutoff (the newest anchor a backup could carry) and
every entry after it, so the anchor of any retained backup survives a quiet period. Removes only whole segments every
entry of which comes before that kept entry, never edits a segment, and never removes the segment holding the
database's current anchor.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from concord.ledger.writer import LedgerWriter

log = logging.getLogger("concord.ledger")


def prune(writer: LedgerWriter, cutoff: datetime, read_anchor: Callable[[], int | None]) -> list[str]:
    """``read_anchor`` is called under the writer lock, so no ledgered write can move the anchor meanwhile."""
    removed: list[str] = []
    with writer.lock():
        anchor_seq = read_anchor()
        entries = list(writer.storage.entries())
        # Only a committed genesis or action entry can be a backup's anchor; a marker after it is not one.
        state = writer.state()
        older = [e for e in entries if e.kind in ("genesis", "action") and e.seq in state.committed
                 and datetime.fromisoformat(e.time) < cutoff]
        if not older:
            return removed
        kept_seq = older[-1].seq
        for segment in writer.storage.segments():
            seqs = [e.seq for e in writer.storage.segment_entries(segment)]
            if seqs and max(seqs) < kept_seq and (anchor_seq is None or anchor_seq not in seqs):
                writer.storage.remove_segment(segment)
                removed.append(segment)
    log.info("ledger prune removed %d segment(s), kept from sequence %d", len(removed), kept_seq)
    return removed
