"""Direct messages over HTTP: start or read a conversation, list one's own, read and send messages, and acknowledge
the DM-access notice (DM-1, DM-2; ADR 0020 Q3c, Q12a to Q12c, R6e; ADR 0021 Q15d and the conversation-start limit;
`05` "Messages, history, and direct messages")."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from concord import inputs
from concord.api.messages import PAGE, MessagePage, MessageSend, MessageView, _notify, _one, page, view
from concord.auth import CurrentSession, require_session
from concord.conversations import pair, participant_conversation, read_only
from concord.errors import DomainError, error_responses, not_found
from concord.events import personal
from concord.ids import new_id
from concord.messages import DELETED_AUTHOR, history, write

router = APIRouter(tags=["direct messages"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]
_REFUSALS = error_responses("unauthenticated", "forbidden", "not_found", "conflict", "rate_limited", "unavailable",
                            "internal")


class ConversationStart(inputs.RequestModel):
    username: str  # the peer, case-insensitive (Q2a); one's own username starts the self-conversation (Q12b)


class Peer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: str
    username: str | None
    display_name: str


class ConversationView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    peer: Peer
    created_at: datetime
    last_activity_at: datetime
    read_only: bool  # the other participant deleted their account (Q15d)


class ConversationList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversations: list[ConversationView]


def _view(connection, conversation_id: str, me: str) -> ConversationView:  # noqa: ANN001
    row = connection.execute(text(
        "SELECT c.id, c.created_at, c.last_activity_at, a.id AS peer, a.username, a.display_name, a.state"
        " FROM conversations c JOIN accounts a ON a.id = CASE WHEN c.account_low = :me THEN c.account_high"
        " ELSE c.account_low END WHERE c.id = :c"), {"c": conversation_id, "me": me}).one()
    gone = row.state == "deleted"
    return ConversationView(id=row.id, peer=Peer(account_id=row.peer, username=None if gone else row.username,
                                                 display_name=DELETED_AUTHOR if gone else
                                                 (row.display_name or row.username)),
                            created_at=row.created_at, last_activity_at=row.last_activity_at, read_only=gone)


@router.post("/conversations", operation_id="startConversation", response_model=ConversationView,
             responses=_REFUSALS)
def start(body: ConversationStart, current: SessionDep, request: Request, response: Response) -> ConversationView:
    """Every start counts against the per-account limit, a repeat that returns the existing conversation included
    (ADR 0021). An unknown or deleted username is ``NotFound``. A new conversation's creation event goes on each
    participant's account stream, once for a self-conversation (M1a)."""
    state = request.app.state
    state.rate_limits.conversation_start(current.account_id)
    with state.engine.connect() as connection:
        peer = connection.execute(text("SELECT id FROM accounts WHERE username = :u AND instance = :i"
                                       " AND state <> 'deleted'"),
                                  {"u": inputs.fold(body.username), "i": current.instance}).scalar()
        if peer is None:
            raise not_found()
        low, high = pair(current.account_id, peer)
        now = state.clock.now()
        created = connection.execute(text(
            "INSERT INTO conversations (id, instance, account_low, account_high, created_at, last_activity_at)"
            " VALUES (:id, :i, :l, :h, :t, :t) ON CONFLICT (account_low, account_high) DO NOTHING RETURNING id"),
            {"id": new_id(), "i": current.instance, "l": low, "h": high, "t": now}).scalar()
        conversation = created or connection.execute(text(
            "SELECT id FROM conversations WHERE account_low = :l AND account_high = :h"),
            {"l": low, "h": high}).scalar()
        if created:
            for participant in sorted({low, high}):
                personal(connection, participant, "conversation.created", now, current.account_id,
                         {"conversation": conversation}, current.instance)
        result = _view(connection, conversation, current.account_id)
        connection.commit()
    response.status_code = 201 if created else 200
    return result


@router.get("/conversations", operation_id="listConversations", response_model=ConversationList,
            responses=_REFUSALS)
def list_conversations(current: SessionDep, request: Request) -> ConversationList:
    """Only the caller's conversations, most recently active first, never content (Q12a, Q3c)."""
    with request.app.state.engine.connect() as connection:
        ids = connection.execute(text(
            "SELECT id FROM conversations WHERE instance = :i AND :a IN (account_low, account_high)"
            " ORDER BY last_activity_at DESC, id COLLATE \"C\""),
            {"i": current.instance, "a": current.account_id}).scalars().all()
        return ConversationList(conversations=[_view(connection, c, current.account_id) for c in ids])


@router.get("/conversations/{conversation}", operation_id="readConversation", response_model=ConversationView,
            responses=_REFUSALS)
def read_conversation(conversation: str, current: SessionDep, request: Request) -> ConversationView:
    with request.app.state.engine.connect() as connection:
        participant_conversation(connection, conversation, current)
        return _view(connection, conversation, current.account_id)


@router.get("/conversations/{conversation}/messages", operation_id="readConversationMessages",
            response_model=MessagePage, responses=_REFUSALS)
def read_messages(conversation: str, current: SessionDep, request: Request, before: int | None = Query(None, ge=1),
                  limit: int = Query(PAGE, ge=1, le=100)) -> MessagePage:
    with request.app.state.engine.connect() as connection:
        participant_conversation(connection, conversation, current)
        return page(history(connection, "conversation", conversation, before=before, limit=limit), limit)


@router.post("/conversations/{conversation}/messages", operation_id="sendDirectMessage", status_code=201,
             response_model=MessageView, responses=_REFUSALS)
def send(conversation: str, body: MessageSend, current: SessionDep, request: Request) -> MessageView:
    """A participant who has acknowledged the DM-access notice (R6e); read-only once the other participant deleted
    their account (Q15d). Nothing is written on a refusal."""
    state = request.app.state
    with state.engine.connect() as connection:
        found = participant_conversation(connection, conversation, current, lock=True)
        acknowledged = connection.execute(text("SELECT dm_notice_acknowledged_at FROM accounts WHERE id = :a"),
                                          {"a": current.account_id}).scalar()
        if acknowledged is None:
            connection.rollback()
            raise DomainError.named("DirectMessageNoticeNotAcknowledged")
        if read_only(connection, found, current.account_id):
            connection.rollback()
            raise DomainError.named("ConversationReadOnly")
        now = state.clock.now()
        written = write(connection, instance=current.instance, kind="conversation", container=conversation,
                        author=current.account_id, body=body.body, now=now)
        connection.execute(text("UPDATE conversations SET last_activity_at = :t WHERE id = :c"),
                           {"t": now, "c": conversation})
        row = _one(connection, written.id)
        connection.commit()
    _notify(request)
    return view(row)


@router.post("/account/notice-acknowledgements", operation_id="acknowledgeDmNotice", status_code=204,
             responses=_REFUSALS)
def acknowledge(current: SessionDep, request: Request) -> Response:
    """Records the DM-access notice acknowledgement once; repeating it changes nothing (R6e)."""
    now = request.app.state.clock.now()
    with request.app.state.engine.begin() as connection:
        changed = connection.execute(text("UPDATE accounts SET dm_notice_acknowledged_at = :t WHERE id = :a"
                                          " AND dm_notice_acknowledged_at IS NULL RETURNING id"),
                                     {"t": now, "a": current.account_id}).first()
        if changed:  # a personal notice event (M1a)
            personal(connection, current.account_id, "notice.acknowledged", now, current.account_id,
                     {"account": current.account_id}, current.instance)
    return Response(status_code=204)

