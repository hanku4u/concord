"""Ledger entries: canonical JSON lines in one SHA-256 hash chain (`06` P53).

Every entry has a sequence number. ``kind`` is ``genesis`` (written by ``concord setup``), ``action`` (a ledgered
action), ``commit`` (marks the action entry ``ref`` as committed), or ``cancel`` (marks it as rolled back). An entry
holds identifiers only: never content, a password hash, or a credential.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from concord.ids import is_id

GENESIS_PREV = "0" * 64


class LedgerAction(StrEnum):
    MESSAGE_DELETE = "message_delete"
    CHANNEL_DELETE = "channel_delete"
    SERVER_DELETE = "server_delete"
    ACCOUNT_DELETE = "account_delete"
    ACCOUNT_DEACTIVATE = "account_deactivate"
    ACCOUNT_REACTIVATE = "account_reactivate"
    INSTANCE_ADMINISTRATOR_GRANT = "instance_administrator_grant"
    INSTANCE_ADMINISTRATOR_REVOKE = "instance_administrator_revoke"
    AGENT_REMOVAL = "agent_removal"
    PASSWORD_CHANGE = "password_change"


DELETER_KINDS = frozenset({"author", "administrator", "tagging_user"})


@dataclass(frozen=True)
class Entry:
    seq: int
    time: str
    kind: str
    prev: str
    action: str | None = None
    targets: dict[str, str] = field(default_factory=dict)
    deleter: str | None = None
    ref: int | None = None

    def __post_init__(self) -> None:
        if self.kind not in ("genesis", "action", "commit", "cancel"):
            raise ValueError("unknown ledger entry kind")
        if self.kind == "action":
            if self.action not in {a.value for a in LedgerAction}:
                raise ValueError("unknown ledgered action")
            if not self.targets or not all(is_id(v) for v in self.targets.values()):
                raise ValueError("ledger targets are opaque identifiers only")
        if self.kind == "action" and (self.action == LedgerAction.MESSAGE_DELETE) != (self.deleter is not None):
            raise ValueError("a message deletion records its deleter kind, and only a message deletion does")
        if self.deleter is not None and self.deleter not in DELETER_KINDS:
            raise ValueError("unknown deleter kind")
        if self.kind in ("commit", "cancel") and self.ref is None:
            raise ValueError("a marker names the entry it resolves")

    def encode(self) -> bytes:
        body = {
            "seq": self.seq, "time": self.time, "kind": self.kind, "prev": self.prev, "action": self.action,
            "targets": self.targets, "deleter": self.deleter, "ref": self.ref,
        }
        return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.encode()).hexdigest()

    @property
    def day(self) -> str:
        return self.time[:10]

    @classmethod
    def decode(cls, line: bytes) -> Entry:
        data = json.loads(line)
        return cls(seq=data["seq"], time=data["time"], kind=data["kind"], prev=data["prev"], action=data["action"],
                   targets=data["targets"], deleter=data["deleter"], ref=data["ref"])


def timestamp(moment: datetime) -> str:
    if moment.tzinfo is None:
        raise ValueError("ledger times are timezone-aware")
    return moment.astimezone(UTC).isoformat()
