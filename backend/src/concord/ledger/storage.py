"""Ledger storage adapters (`06` P53, "Protection" and "Object-storage variant").

The file adapter keeps one segment file per UTC day, ``YYYY-MM-DD.jsonl``. It opens segments only in append mode and
fsyncs each write before returning, so the durable acknowledgement is real; it has no method that rewrites or
truncates. Only ``prune`` removes a whole segment, and only ``concord ledger prune`` calls it.

The object adapter stores each entry as its own create-only object keyed by zero-padded sequence under a day prefix,
through an ``ObjectClient``. A create that finds its key taken fails closed.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Protocol

from concord.ledger.entry import Entry


class LedgerStorageError(Exception):
    """The ledger cannot be read or written."""


class LedgerCorrupt(Exception):
    """A stored entry cannot be decoded (for example a line torn by a crash mid-append)."""


def _decode(data: bytes) -> Entry:
    try:
        return Entry.decode(data)
    except (ValueError, KeyError, TypeError):
        raise LedgerCorrupt("a ledger entry cannot be decoded") from None


class LedgerStorage(Protocol):
    def entries(self) -> Iterator[Entry]: ...
    def append(self, entry: Entry) -> None: ...
    def segments(self) -> list[str]: ...
    def segment_entries(self, segment: str) -> list[Entry]: ...
    def remove_segment(self, segment: str) -> None: ...
    def check_available(self) -> None: ...


class FileLedgerStorage:
    def __init__(self, root: Path) -> None:
        self.root = root

    def check_available(self) -> None:
        if not self.root.is_dir() or not os.access(self.root, os.W_OK | os.X_OK):
            raise LedgerStorageError("the ledger location is missing or not writable")

    def segments(self) -> list[str]:
        return sorted(p.stem for p in self.root.glob("*.jsonl"))

    def segment_entries(self, segment: str) -> list[Entry]:
        data = (self.root / f"{segment}.jsonl").read_bytes()
        return [_decode(line) for line in data.splitlines() if line]

    def entries(self) -> Iterator[Entry]:
        # Sequence order, whatever the segment days say.
        yield from sorted((e for seg in self.segments() for e in self.segment_entries(seg)), key=lambda e: e.seq)

    def append(self, entry: Entry) -> None:
        path = self.root / f"{entry.day}.jsonl"
        created = not path.exists()
        try:
            fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o640)
            try:
                os.write(fd, entry.encode() + b"\n")
                os.fsync(fd)
            finally:
                os.close(fd)
            if created:
                dir_fd = os.open(self.root, os.O_RDONLY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
        except OSError as exc:
            raise LedgerStorageError(f"cannot append to the ledger ({type(exc).__name__})") from None

    def remove_segment(self, segment: str) -> None:
        (self.root / f"{segment}.jsonl").unlink()


class ObjectClient(Protocol):
    def put_if_absent(self, key: str, data: bytes) -> bool: ...
    def get(self, key: str) -> bytes: ...
    def list(self, prefix: str = "") -> list[str]: ...
    def delete(self, key: str) -> None: ...


class ObjectLedgerStorage:
    """Delegated, DOC-2. The S3-compatible client binding arrives at `06` stage 6.

    Until then this adapter is exercised with a test client.
    """

    def __init__(self, client: ObjectClient) -> None:
        self.client = client

    def check_available(self) -> None:
        try:
            self.client.list("")
        except Exception as exc:  # noqa: BLE001
            raise LedgerStorageError(f"the ledger object store is unreachable ({type(exc).__name__})") from None

    def _keys(self) -> list[str]:
        return sorted(self.client.list(""))

    def segments(self) -> list[str]:
        return sorted({key.split("/", 1)[0] for key in self._keys()})

    def segment_entries(self, segment: str) -> list[Entry]:
        return [_decode(self.client.get(k)) for k in self._keys() if k.startswith(f"{segment}/")]

    def entries(self) -> Iterator[Entry]:
        yield from sorted((_decode(self.client.get(k)) for k in self._keys()), key=lambda e: e.seq)

    def append(self, entry: Entry) -> None:
        key = f"{entry.day}/{entry.seq:020d}"
        try:
            created = self.client.put_if_absent(key, entry.encode())
        except Exception as exc:  # noqa: BLE001
            raise LedgerStorageError(f"cannot append to the ledger ({type(exc).__name__})") from None
        if not created:
            raise LedgerStorageError("a ledger entry with that sequence already exists")

    def remove_segment(self, segment: str) -> None:
        for key in self._keys():
            if key.startswith(f"{segment}/"):
                self.client.delete(key)
