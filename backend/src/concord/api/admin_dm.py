"""An instance administrator views a direct message by naming its two accounts (DM-2; ADR 0020 R6b, M5d, Q13d;
`04` F8, stage 9; `03` stage 5; `05` "View a DM as an instance administrator").

There is no listing or search of conversations: the caller names both accounts, and the read returns that pair's
conversation and a page of its current messages (tombstones included, Q13e). It is an HTTP read only, with no live
subscription (M5d) and no send, edit, or deletion authority (Q13c, Q13d). Authority is read from the database, under
a share lock, on every request (ADM-8).

Every attempt is audited (AUD-1 to AUD-5; fields A18e). A view writes one "succeeded" record naming the conversation,
in the read's transaction, so the read fails if the record cannot be written (AUD-4). A refusal writes "denied"
records after it rolls back (`03` R6p): ``Forbidden`` for a caller without the authority, ``NotFound`` for a pair
with no conversation on this instance, so probing which pairs have talked leaves a record. A record has one target
and a refused pair may have no conversation, so a refusal writes one denied record per named account (one for a
self-pair), the exception `03` R6p records.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from concord.access import is_instance_administrator
from concord.api.conversations import Peer
from concord.api.messages import PAGE, MessageView, page
from concord.audit import AuditAction, AuditEvent, TargetType, record, record_denied
from concord.auth import CurrentSession, require_session
from concord.conversations import pair
from concord.errors import DomainError, error_responses, forbidden, not_found
from concord.ids import is_id
from concord.messages import DELETED_AUTHOR, history

router = APIRouter(tags=["administration"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]
ACTION = AuditAction.DM_VIEW_BY_INSTANCE_ADMINISTRATOR


class AdminConversationView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: str
    participants: list[Peer]  # one entry for a self-conversation
    messages: list[MessageView]
    next_before: int | None


def _accounts(value: str) -> tuple[str, str]:
    named = value.split(",")
    if len(named) != 2 or not all(is_id(a) for a in named):
        raise DomainError("validation_failed", details={"fields": [{"field": "accounts", "rule": "account_pair"}]})
    return named[0], named[1]


@router.get("/admin/direct-messages", operation_id="viewDirectMessages", response_model=AdminConversationView,
            responses=error_responses("unauthenticated", "forbidden", "not_found", "validation_failed",
                                      "unavailable", "internal"))
def view_direct_messages(current: SessionDep, request: Request,
                         accounts: str = Query(..., description="The two account identifiers, comma-separated"),
                         before: int | None = Query(None, ge=1),
                         limit: int = Query(PAGE, ge=1, le=100)) -> AdminConversationView:
    """An instance administrator only (DM-2; R6b). Audited, including refusals (A18e)."""
    first, second = _accounts(accounts)
    state = request.app.state
    try:
        with state.engine.connect() as connection:
            if not is_instance_administrator(connection, current):
                raise forbidden()
            low, high = pair(first, second)
            conversation = connection.execute(text(
                "SELECT id FROM conversations WHERE account_low = :l AND account_high = :h AND instance = :i"),
                {"l": low, "h": high, "i": current.instance}).scalar()
            if conversation is None:
                raise not_found()
            rows = history(connection, "conversation", conversation, before=before, limit=limit)
            participants = connection.execute(text(
                "SELECT id, username, display_name, state FROM accounts WHERE id IN (:l, :h) ORDER BY id"),
                {"l": low, "h": high}).all()
            record(connection, AuditEvent(ACTION, TargetType.CONVERSATION, conversation, current.account_id),
                   state.clock)
            connection.commit()
    except DomainError as exc:
        if exc.domain_error in ("Forbidden", "NotFound"):
            for account in dict.fromkeys((first, second)):
                record_denied(state.engine, AuditEvent(ACTION, TargetType.ACCOUNT, account, current.account_id),
                              state.clock)
        raise
    listed = page(rows, limit)
    return AdminConversationView(
        conversation_id=conversation,
        participants=[Peer(account_id=p.id, username=None if p.state == "deleted" else p.username,
                           display_name=DELETED_AUTHOR if p.state == "deleted" else (p.display_name or p.username))
                      for p in participants],
        messages=listed.messages, next_before=listed.next_before)
