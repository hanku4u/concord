"""Direct-message conversations: one per pair, reused, a self-conversation included (DM-1; ADR 0020 Q12a, Q12b;
ADR 0021 Q15d; `04` P1b). A conversation is visible only to its two participants; anyone else gets ``NotFound``."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Connection, text

from concord.auth import CurrentSession
from concord.errors import not_found


@dataclass(frozen=True)
class Conversation:
    id: str
    low: str
    high: str

    def other(self, account: str) -> str:
        return self.high if account == self.low else self.low


def pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a.encode() <= b.encode() else (b, a)  # byte order, as the CHECK's COLLATE "C"


def participant_conversation(connection: Connection, conversation: str, current: CurrentSession, *,
                             lock: bool = False) -> Conversation:
    row = connection.execute(text(
        "SELECT id, account_low, account_high FROM conversations WHERE id = :c AND instance = :i"
        " AND :a IN (account_low, account_high)" + (" FOR UPDATE" if lock else "")),
        {"c": conversation, "i": current.instance, "a": current.account_id}).one_or_none()
    if row is None:
        raise not_found()
    return Conversation(row.id, row.account_low, row.account_high)


def read_only(connection: Connection, conversation: Conversation, me: str) -> bool:
    """The other participant deleted their account (Q15d). Their row is share-locked, so a deletion that would make
    the conversation read-only waits for this transaction, or has already committed and is seen."""
    return connection.execute(text("SELECT state = 'deleted' FROM accounts WHERE id = :a FOR SHARE"),
                              {"a": conversation.other(me)}).scalar_one()
