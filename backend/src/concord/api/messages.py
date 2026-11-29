"""Channel messages and edits over HTTP (`04`; `05` "Messages, history, and direct messages"; `03` stage 5)."""

from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict
from sqlalchemy import Connection, text

from concord import inputs
from concord.access import audited, is_instance_administrator, member_of, visible_channel
from concord.auth import CurrentSession, require_session
from concord.audit import AuditAction, AuditEvent, TargetType, record
from concord.errors import DomainError, error_responses, forbidden, not_found
from concord.events import emit
from concord.ledger.entry import LedgerAction
from concord.messages import DELETED_AUTHOR, EDIT_WINDOW, edit, history, write
from concord.retention import version_cutoff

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


def _notify(request: Request) -> None:
    from concord.realtime import wake

    wake(request.app.state)  # after commit (P7)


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
    _notify(request)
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


def _container(connection: Connection, message: str, current: CurrentSession, *, lock: bool,  # noqa: ANN202
               editing: bool = False):
    """The message's container, checked for the caller's current visibility (R7a), then the message row locked."""
    found = connection.execute(text("SELECT channel_id, conversation_id FROM messages WHERE id = :m"),
                               {"m": message}).one_or_none()
    if found is None:
        raise not_found()
    if found.channel_id is not None:
        _, held = visible_channel(connection, found.channel_id, current, lock="share" if lock else False)
        kind, container = "channel", found.channel_id
    else:
        from concord.conversations import participant_conversation, read_only

        held = None
        conversation = participant_conversation(connection, found.conversation_id, current, lock=lock)
        kind, container = "conversation", found.conversation_id
    row = connection.execute(text("SELECT author_account_id, body, created_at, deleted_at FROM messages WHERE id = :m"
                                  + (" FOR UPDATE" if lock else "")), {"m": message}).one_or_none()
    if row is None or row.deleted_at is not None:  # an edit that lost a race to a delete (M4e)
        raise not_found()
    if editing and kind == "conversation" and read_only(connection, conversation, current.account_id):
        connection.rollback()  # the message row before the account row (the global lock order)
        raise DomainError.named("ConversationReadOnly")  # Q15d: no post, and no edit either
    return kind, container, row, held


@router.patch("/messages/{message}", operation_id="editMessage", response_model=MessageView, responses=_REFUSALS)
def edit_message(message: str, body: MessageSend, current: SessionDep, request: Request) -> MessageView:
    """The author, before creation + 24 hours (MSG-1), while they can still see it (R7a). Nobody edits another
    account's message (Q13c): a visible message that is not the caller's is ``Forbidden``."""
    state = request.app.state
    now = state.clock.now()
    with state.engine.connect() as connection:
        kind, container, row, _ = _container(connection, message, current, lock=True, editing=True)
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
    _notify(request)
    return view(updated)


class VersionView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    body: str
    replaced_at: datetime


class VersionList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    versions: list[VersionView]


def _channel_of(connection: Connection, message: str) -> tuple[str | None, str | None]:
    row = connection.execute(text("SELECT m.channel_id, c.server_id FROM messages m LEFT JOIN channels c"
                                  " ON c.id = m.channel_id WHERE m.id = :m"), {"m": message}).one_or_none()
    return (row.channel_id, row.server_id) if row else (None, None)


@router.delete("/messages/{message}", operation_id="deleteMessage", status_code=204, responses=_REFUSALS)
def delete_message(message: str, current: SessionDep, request: Request) -> Response:
    """The author, or a server administrator for another member's server message (MSG-6; a member instance
    administrator counts, R6m); nobody else, and no instance administrator deletes a DM (Q13d; ``Forbidden``, `03`).
    A DM author may still delete their own messages after the other participant deleted their account: Q15d stops
    posting, and MSG-1 and MSG-4 keep the author's deletion. In the P15a order: the message row is locked and the
    caller authorized, the body and every version removed, the M4a tombstone and ``message.deleted`` written, the
    administrator's audit record written, then the ledger entry appended and committed. A refusal writes no ledger
    entry; a refused deletion of another member's server message, the one audited deletion, writes a denied record
    (R6p)."""
    state = request.app.state
    with state.engine.connect() as connection:
        author = connection.execute(text("SELECT author_account_id FROM messages WHERE id = :m"),
                                    {"m": message}).scalar()
        _, server = _channel_of(connection, message)
        instance_administrator = connection.execute(text(
            "SELECT instance_administrator FROM accounts WHERE id = :a"), {"a": current.account_id}).scalar()
        connection.rollback()
    audited_deletion = server is not None and author != current.account_id
    guard = audited(request, AuditAction.MESSAGE_DELETE_BY_ADMINISTRATOR, TargetType.MESSAGE, message, current,
                    server) if audited_deletion else nullcontext()
    with guard, state.engine.connect() as connection:
        try:
            kind, container, row, held = _container(connection, message, current, lock=True)
        except DomainError as exc:
            if exc.domain_error == "NotFound" and server is None and author is not None and instance_administrator:
                raise forbidden() from None  # an instance administrator never deletes a DM (Q13d; `03`)
            raise
        if row.author_account_id == current.account_id:
            deleter = "author"
        elif kind == "channel" and held is not None and held.is_server_administrator:
            deleter = "administrator"
        else:
            connection.rollback()
            raise forbidden()
        now = state.clock.now()
        connection.execute(text("DELETE FROM message_versions WHERE message_id = :m"), {"m": message})
        connection.execute(text("UPDATE messages SET body = NULL, deleted_at = :t, deleter_kind = :k WHERE id = :m"),
                           {"t": now, "k": deleter, "m": message})
        emit(connection, instance=current.instance, kind=kind, stream_id=container, event_type="message.deleted",
             occurred_at=now, actor=current.account_id, subject={"message": message, kind: container},
             payload={"deleted_at": now.isoformat(), "deleter_kind": deleter})
        if deleter == "administrator":
            record(connection, AuditEvent(AuditAction.MESSAGE_DELETE_BY_ADMINISTRATOR, TargetType.MESSAGE, message,
                                          current.account_id, server_id=server), state.clock)
        state.ledger_writer.write(connection, LedgerAction.MESSAGE_DELETE, {"message": message}, deleter)
    _notify(request)
    return Response(status_code=204)


@router.get("/messages/{message}/versions", operation_id="readMessageVersions", response_model=VersionList,
            responses=_REFUSALS)
def read_versions(message: str, current: SessionDep, request: Request) -> VersionList:
    """A server message's versions: a server administrator of its server, a member instance administrator included
    (MSG-2; R6m); a member who is not one gets ``Forbidden``, a non-member ``NotFound``. A direct message's versions:
    an instance administrator only (MSG-2; `01` T47); a participant who is not one gets ``Forbidden``, anyone else
    ``NotFound``. Every read is audited (A18a), and every refusal writes a denied record (`03` R6p). The message row
    is share-locked, so a deletion cannot commit between the check and the read. A version past edit-history
    retention is never returned, purged or not (MSG-3; Q16b)."""
    state = request.app.state
    with state.engine.connect() as connection:
        located = connection.execute(text(
            "SELECT m.channel_id, ch.server_id, m.conversation_id FROM messages m LEFT JOIN channels ch"
            " ON ch.id = m.channel_id LEFT JOIN conversations cv ON cv.id = m.conversation_id"
            " WHERE m.id = :m AND (ch.id IS NOT NULL OR cv.instance = :i)"),
            {"m": message, "i": current.instance}).one_or_none()
    if located is None:
        raise not_found()
    channel, server, conversation = located
    with audited(request, AuditAction.PREVIOUS_VERSION_VIEW, TargetType.MESSAGE, message, current, server), \
            state.engine.connect() as connection:
        # The message row before any account row (the global lock order, `concord.access`).
        deleted = connection.execute(text("SELECT deleted_at FROM messages WHERE id = :m FOR SHARE"),
                                     {"m": message}).scalar()
        if channel is not None:
            _, held = visible_channel(connection, channel, current)
            if not held.is_server_administrator:
                raise forbidden()
        elif not is_instance_administrator(connection, current):
            participant = connection.execute(text(
                "SELECT 1 FROM conversations WHERE id = :c AND :a IN (account_low, account_high)"),
                {"c": conversation, "a": current.account_id}).first()
            raise forbidden() if participant else not_found()
        if deleted is not None:
            raise not_found()
        rows = connection.execute(text("SELECT version, body, replaced_at FROM message_versions WHERE message_id = :m"
                                       " AND replaced_at > :expired ORDER BY version"),
                                  {"m": message, "expired": version_cutoff(state.config.settings.retention,
                                                                           state.clock.now())}).all()
        record(connection, AuditEvent(AuditAction.PREVIOUS_VERSION_VIEW, TargetType.MESSAGE, message,
                                      current.account_id, server_id=server), state.clock)
        connection.commit()
    return VersionList(versions=[VersionView(version=r.version, body=r.body, replaced_at=r.replaced_at)
                                 for r in rows])
