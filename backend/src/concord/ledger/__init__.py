"""The deletion ledger (MSG-7, MSG-12, MSG-13; ADR 0021; `06` P53 to P56)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from concord.clock import Clock
    from concord.config import LedgerConfig
    from concord.ledger.writer import LedgerWriter


def make_writer(ledger: LedgerConfig, clock: Clock) -> LedgerWriter:
    """The file-variant writer for a configured ledger location.

    The object variant gets its client binding at `06` stage 6.
    """
    from concord.ledger.storage import FileLedgerStorage
    from concord.ledger.writer import LedgerWriter

    if ledger.variant != "file":
        raise ValueError("only the file ledger variant has a storage binding until `06` stage 6")
    return LedgerWriter(FileLedgerStorage(ledger.path), ledger.path, clock)
