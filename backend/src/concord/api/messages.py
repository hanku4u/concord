"""Channel messages and edits over HTTP (`04`; `05` "Messages, history, and direct messages"; `03` stage 5)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from pydantic import AfterValidator, BaseModel, ConfigDict
from sqlalchemy import Connection, text

from concord import inputs
from concord.access import visible_channel
from concord.auth import CurrentSession, require_session
from concord.errors import DomainError, error_responses, not_found
from concord.messages import DELETED_AUTHOR, EDIT_WINDOW, edit, history, write

router = APIRouter(tags=["messages"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]
Body = Annotated[str, AfterValidator(inputs.message_body)]
_REFUSALS = error_responses("unauthenticated", "forbidden", "not_found", "conflict", "rate_limited", "unavailable",
                            "internal")
PAGE = 50  # history page size, at most 100 per request (API-3; delegated, DOC-2)


class MessageSend(inputs.RequestModel):
    body: Body


class Author(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str  # "account" (an agent author is `09`'s, `05` P32)
    account_id: str | None
    username: str | None
    display_name: str


class MessageView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    author: Author
    body: str | None  # None for a "Message deleted" placeholder (Q13e)
    deleted: bool
    created_at: datetime
    edited_at: datetime | None
    stream_sequence: int


class MessagePage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[MessageView]  # newest first
    next_before: int | None  # pass as `before` for the next older page; None when there is none


def view(row) -> MessageView:  # noqa: ANN001
    gone = row.author_account_id is None or row.state == "deleted"
    author = Author(kind="account", account_id=row.author_account_id, username=None if gone else row.username,
                    display_name=DELETED_AUTHOR if gone else (row.display_name or row.username))
    return MessageView(id=row.id, author=author, body=row.body, deleted=row.deleted_at is not None,
                       created_at=row.created_at, edited_at=row.edited_at, stream_sequence=row.stream_sequence)


def page(rows: list, limit: int) -> MessagePage:
    return MessagePage(messages=[view(r) for r in rows],
                       next_before=rows[-1].stream_sequence if len(rows) == limit else None)


@router.post("/channels/{channel}/messages", operation_id="sendChannelMessage", status_code=201,
             response_model=MessageView, responses=_REFUSALS)
def send(channel: str, body: MessageSend, current: SessionDep, request: Request) -> MessageView:
    """Whoever can see the channel, authorized before any write or event (RT-7)."""
    state = request.app.state
    with state.engine.connect() as connection:
        visible_channel(connection, channel, current, lock="share")  # access changes, which lock it, wait
        written = write(connection, instance=current.instance, kind="channel", container=channel,
                        author=current.account_id, body=body.body, now=state.clock.now())
        row = _one(connection, written.id)
        connection.commit()
    return view(row)


@router.get("/channels/{channel}/messages", operation_id="readChannelMessages", response_model=MessagePage,
            responses=_REFUSALS)
def read(channel: str, current: SessionDep, request: Request, before: int | None = Query(None, ge=1),
         limit: int = Query(PAGE, ge=1, le=100)) -> MessagePage:
    with request.app.state.engine.connect() as connection:
        visible_channel(connection, channel, current)
        return page(history(connection, "channel", channel, before=before, limit=limit), limit)


def _one(connection: Connection, message: str):  # noqa: ANN202
    return connection.execute(text(
        "SELECT m.id, m.author_account_id, a.username, a.display_name, a.state, m.body, m.created_at, m.edited_at,"
        " m.deleted_at, m.stream_sequence FROM messages m LEFT JOIN accounts a ON a.id = m.author_account_id"
        " WHERE m.id = :m"), {"m": message}).one()


def _container(connection: Connection, message: str, current: CurrentSession, *, lock: bool):  # noqa: ANN202
    """The message's container, checked for the caller's current visibility (R7a), then the message row locked."""
    found = connection.execute(text("SELECT channel_id, conversation_id FROM messages WHERE id = :m"),
                               {"m": message}).one_or_none()
    if found is None:
        raise not_found()
    if found.channel_id is not None:
        visible_channel(connection, found.channel_id, current, lock="share" if lock else False)
        kind, container = "channel", found.channel_id
    else:
        from concord.conversations import participant_conversation, read_only

        conversation = participant_conversation(connection, found.conversation_id, current, lock=lock)
        kind, container = "conversation", found.conversation_id
    row = connection.execute(text("SELECT author_account_id, body, created_at, deleted_at FROM messages WHERE id = :m"
                                  + (" FOR UPDATE" if lock else "")), {"m": message}).one_or_none()
    if row is None or row.deleted_at is not None:  # an edit that lost a race to a delete (M4e)
        raise not_found()
    if lock and kind == "conversation" and read_only(connection, conversation, current.account_id):
        connection.rollback()  # the message row before the account row (the global lock order)
        raise DomainError.named("ConversationReadOnly")  # Q15d: no post, and no edit either
    return kind, container, row


@router.patch("/messages/{message}", operation_id="editMessage", response_model=MessageView, responses=_REFUSALS)
def edit_message(message: str, body: MessageSend, current: SessionDep, request: Request) -> MessageView:
    """The author, before creation + 24 hours (MSG-1), while they can still see it (R7a). Nobody edits another
    account's message (Q13c): a visible message that is not the caller's is ``Forbidden``."""
    from concord.errors import forbidden

    state = request.app.state
    now = state.clock.now()
    with state.engine.connect() as connection:
        kind, container, row = _container(connection, message, current, lock=True)
        if row.author_account_id != current.account_id:
            connection.rollback()
            raise forbidden()
        if now >= row.created_at + EDIT_WINDOW:
            connection.rollback()
            raise DomainError.named("EditWindowExpired")
        edit(connection, instance=current.instance, kind=kind, container=container, message=message,
             editor=current.account_id, body=body.body, now=now, previous=row.body)
        updated = _one(connection, message)
        connection.commit()
    return view(updated)

