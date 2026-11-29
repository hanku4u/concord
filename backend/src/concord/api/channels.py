"""Channels: creation, listing, reading, rename, deletion, private-channel access, and creator access (SRV-2 to
SRV-8, MSG-4, MSG-13; ADR 0020 Q9a to Q9d, Q10a to Q10d, R4a to R4j, R6h, R6o; ADR 0021 Q9c; `01` "Channel";
`03` stage 3)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

import sqlalchemy.exc
from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict
from sqlalchemy import Connection, text

from concord import inputs
from concord.access import Channel, audited, can_manage, managed_channel, member_of, visible_channel
from concord.audit import AuditAction, AuditEvent, TargetType, record
from concord.auth import CurrentSession, require_session
from concord.domain import membership
from concord.errors import DomainError, error_responses, forbidden, not_found
from concord.events import control
from concord.ids import new_id
from concord.ledger.entry import LedgerAction

router = APIRouter(tags=["channels"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]
ChannelName = Annotated[str, AfterValidator(inputs.channel_name)]
_REFUSALS = error_responses("unauthenticated", "forbidden", "not_found", "conflict", "unavailable", "internal")


class ChannelCreate(inputs.RequestModel):
    name: ChannelName
    private: bool = False


class ChannelRename(inputs.RequestModel):
    name: ChannelName


class ChannelView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    server_id: str
    name: str
    private: bool
    created_at: datetime
    # Whether the caller may rename, delete, and (for a private channel) manage access to it: a server administrator,
    # or the creator while their access stands (UI-6; Q9c; SRV-6, SRV-7). The caller's own authority only; it never
    # says who the creator is.
    can_manage: bool


class ChannelList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    channels: list[ChannelView]


def _channel_view(row, held) -> ChannelView:  # noqa: ANN001
    """UI-6's flag is ``access.can_manage`` itself (Q9c; SRV-6, SRV-7), so the rule stays in one place."""
    found = Channel(row.id, row.server_id, row.name, row.private, row.creator_account_id, row.creator_access_revoked)
    return ChannelView(id=row.id, server_id=row.server_id, name=row.name, private=row.private,
                       created_at=row.created_at, can_manage=held is not None and can_manage(found, held))


def _view(connection: Connection, channel_id: str, current: CurrentSession) -> ChannelView:
    row = connection.execute(text(
        "SELECT id, server_id, name, private, created_at, creator_account_id, creator_access_revoked FROM channels"
        " WHERE id = :c"), {"c": channel_id}).one()
    return _channel_view(row, membership(connection, row.server_id, current.account_id))


def _name_taken(exc: sqlalchemy.exc.IntegrityError) -> bool:
    return getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "channels_server_name"


@router.post("/servers/{server}/channels", operation_id="createChannel", status_code=201, response_model=ChannelView,
             responses=_REFUSALS)
def create_channel(server: str, body: ChannelCreate, current: SessionDep, request: Request) -> ChannelView:
    """Every member may create a channel, private or not (SRV-3); privacy never changes afterwards (R4i)."""
    state = request.app.state
    channel = new_id()
    with state.engine.connect() as connection:
        # Server first (the global lock order), then the caller's membership, so a concurrent removal cannot race
        # the creator key or deadlock against the removal's server lock.
        connection.execute(text("SELECT 1 FROM servers WHERE id = :s AND instance = :i FOR SHARE"),
                           {"s": server, "i": current.instance})
        member_of(connection, server, current, lock=True)
        try:
            connection.execute(text(
                "INSERT INTO channels (id, server_id, name, private, creator_account_id, created_at)"
                " VALUES (:c, :s, :n, :p, :a, :t)"),
                {"c": channel, "s": server, "n": body.name, "p": body.private, "a": current.account_id,
                 "t": state.clock.now()})
        except sqlalchemy.exc.IntegrityError as exc:
            connection.rollback()
            if _name_taken(exc):
                raise DomainError.named("ChannelNameTaken") from None
            raise
        control(connection, server, "channel.created", state.clock.now(), current.account_id, {"channel": channel},
                current.instance, {"private": body.private})
        view = _view(connection, channel, current)
        connection.commit()
    return view


@router.get("/servers/{server}/channels", operation_id="listChannels", response_model=ChannelList,
            responses=_REFUSALS)
def list_channels(server: str, current: SessionDep, request: Request) -> ChannelList:
    """The channels the caller can see, alphabetically (Q9a)."""
    with request.app.state.engine.connect() as connection:
        held = member_of(connection, server, current)
        rows = connection.execute(text(
            "SELECT c.id, c.server_id, c.name, c.private, c.created_at, c.creator_account_id, c.creator_access_revoked"
            " FROM channels c WHERE c.server_id = :s AND ("
            " NOT c.private OR :admin OR (c.creator_account_id = :a AND NOT c.creator_access_revoked)"
            " OR (c.creator_account_id IS DISTINCT FROM :a AND EXISTS"
            " (SELECT 1 FROM channel_grants g WHERE g.channel_id = c.id AND g.account_id = :a)))"
            " ORDER BY c.name COLLATE \"C\""),
            {"s": server, "a": current.account_id, "admin": held.is_server_administrator}).all()
    return ChannelList(channels=[_channel_view(r, held) for r in rows])


@router.get("/channels/{channel}", operation_id="readChannel", response_model=ChannelView, responses=_REFUSALS)
def read_channel(channel: str, current: SessionDep, request: Request) -> ChannelView:
    with request.app.state.engine.connect() as connection:
        visible_channel(connection, channel, current)
        return _view(connection, channel, current)


@router.patch("/channels/{channel}", operation_id="renameChannel", response_model=ChannelView, responses=_REFUSALS)
def rename_channel(channel: str, body: ChannelRename, current: SessionDep, request: Request) -> ChannelView:
    with request.app.state.engine.connect() as connection:
        managed_channel(connection, channel, current, lock=True)
        try:
            connection.execute(text("UPDATE channels SET name = :n WHERE id = :c"), {"n": body.name, "c": channel})
            found = connection.execute(text("SELECT server_id, private FROM channels WHERE id = :c"),
                                       {"c": channel}).one()
            control(connection, found.server_id, "channel.renamed", request.app.state.clock.now(),
                    current.account_id, {"channel": channel}, current.instance, {"private": found.private})
        except sqlalchemy.exc.IntegrityError as exc:
            connection.rollback()
            if _name_taken(exc):
                raise DomainError.named("ChannelNameTaken") from None
            raise
        view = _view(connection, channel, current)
        connection.commit()
    return view


@router.delete("/channels/{channel}", operation_id="deleteChannel", status_code=204, responses=_REFUSALS)
def delete_channel(channel: str, current: SessionDep, request: Request) -> Response:
    """The server row is locked first, so two deletions cannot both pass the at-least-one-channel check (SRV-2; Q9d,
    delegated, DOC-2). Every check finishes before the ledger is touched (ADR 0021). The cascade removes the
    channel's grants; its messages and agent assignments join with `04` and `09`."""
    state = request.app.state
    server_id = None
    with state.engine.connect() as connection:
        server_id = connection.execute(text("SELECT server_id FROM channels WHERE id = :c"), {"c": channel}).scalar()
        connection.rollback()
    with audited(request, AuditAction.CHANNEL_DELETE, TargetType.CHANNEL, channel, current, server_id), \
            state.engine.connect() as connection:
        found: Channel
        found, _ = visible_channel(connection, channel, current)
        connection.rollback()
        # Server (exclusive, for the at-least-one-channel count), then channel, then the caller's membership.
        connection.execute(text("SELECT 1 FROM servers WHERE id = :s FOR UPDATE"), {"s": found.server_id})
        found, _ = managed_channel(connection, channel, current, lock=True)
        remaining = connection.execute(text("SELECT count(*) FROM channels WHERE server_id = :s"),
                                       {"s": found.server_id}).scalar_one()
        if remaining <= 1:
            connection.rollback()
            raise DomainError.named("LastChannelDeletionForbidden")
        connection.execute(text("DELETE FROM channels WHERE id = :c"), {"c": channel})
        control(connection, found.server_id, "channel.deleted", state.clock.now(), current.account_id,
                {"channel": channel}, current.instance, {"private": found.private})
        record(connection, AuditEvent(AuditAction.CHANNEL_DELETE, TargetType.CHANNEL, channel, current.account_id,
                                      server_id=found.server_id), state.clock)
        state.ledger_writer.write(connection, LedgerAction.CHANNEL_DELETE, {"channel": channel,
                                                                           "server": found.server_id})
    return Response(status_code=204)


def _server_of(request: Request, channel: str) -> str | None:
    with request.app.state.engine.connect() as connection:
        return connection.execute(text("SELECT server_id FROM channels WHERE id = :c"), {"c": channel}).scalar()


def _private_managed(connection: Connection, channel: str, current: CurrentSession) -> Channel:
    found, held = visible_channel(connection, channel, current, lock=True)
    if not found.private:
        connection.rollback()
        raise not_found()  # only private channels have access to manage (delegated, DOC-2)
    if not can_manage(found, held):
        connection.rollback()
        raise forbidden()
    return found


def _target_member(connection: Connection, found: Channel, account: str) -> None:
    """The target must be a current member (``NotAMember``), locked so a concurrent removal cannot race the grant.
    The creator's own access is the revocation flag alone, so the creator is not a grant target (``Forbidden``;
    delegated, DOC-2)."""
    if membership(connection, found.server_id, account, lock=True) is None:
        connection.rollback()
        raise DomainError.named("NotAMember")
    if account == found.creator_account_id:
        connection.rollback()
        raise forbidden()


def _audit_access(connection: Connection, request: Request, current: CurrentSession, found: Channel,
                  account: str, event: str) -> None:
    control(connection, found.server_id, event, request.app.state.clock.now(), current.account_id,
            {"channel": found.id, "account": account}, current.instance, {"private": True})
    record(connection, AuditEvent(AuditAction.PRIVATE_CHANNEL_ACCESS_CHANGE, TargetType.ACCOUNT, account,
                                  current.account_id, server_id=found.server_id), request.app.state.clock)


class AccessMember(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: str
    username: str
    display_name: str


class AccessList(BaseModel):
    """A private channel's access list (UI-2): no content, only who may see the channel."""

    model_config = ConfigDict(extra="forbid")
    grantees: list[AccessMember]
    creator: AccessMember | None  # None once the creator's membership ended (the creator column is cleared)
    creator_access_revoked: bool


@router.get("/channels/{channel}/access", operation_id="readChannelAccess", response_model=AccessList,
            responses=_REFUSALS)
def read_access(channel: str, current: SessionDep, request: Request) -> AccessList:
    """The creator while their access stands, or a server administrator of the channel's server (UI-2; SRV-6, SRV-7).
    A caller who cannot see the channel gets ``NotFound``, one who can but may not manage it ``Forbidden`` (R6h).
    A non-private channel has no access list and gets ``NotFound``, as its management operations do, so the refusal
    discloses no more than the channel's visibility (delegated, DOC-2). A read: not audited (AUD-1)."""
    with request.app.state.engine.connect() as connection:
        found, held = visible_channel(connection, channel, current)
        if not found.private:
            raise not_found()
        if not can_manage(found, held):
            raise forbidden()
        rows = connection.execute(text(
            "SELECT a.id, a.username, COALESCE(a.display_name, a.username) AS display_name FROM channel_grants g"
            " JOIN accounts a ON a.id = g.account_id WHERE g.channel_id = :c ORDER BY a.username COLLATE \"C\""),
            {"c": channel}).all()
        creator = connection.execute(text(
            "SELECT a.id, a.username, COALESCE(a.display_name, a.username) AS display_name FROM accounts a"
            " WHERE a.id = :a"), {"a": found.creator_account_id}).one_or_none() if found.creator_account_id else None
    member = lambda row: AccessMember(account_id=row.id, username=row.username,  # noqa: E731
                                      display_name=row.display_name)
    return AccessList(grantees=[member(r) for r in rows], creator=member(creator) if creator else None,
                      creator_access_revoked=found.creator_access_revoked)


@router.post("/channels/{channel}/access/{account}", operation_id="grantChannelAccess", status_code=204,
             responses=_REFUSALS)
def grant_access(channel: str, account: str, current: SessionDep, request: Request) -> Response:
    """The creator with access or a server administrator adds a member (SRV-6; R4b). A non-member target is
    ``NotAMember``; a grant already held changes nothing and is not audited."""
    with audited(request, AuditAction.PRIVATE_CHANNEL_ACCESS_CHANGE, TargetType.ACCOUNT, account, current,
                 _server_of(request, channel)), request.app.state.engine.connect() as connection:
        found = _private_managed(connection, channel, current)
        _target_member(connection, found, account)
        added = connection.execute(text(
            "INSERT INTO channel_grants (channel_id, server_id, account_id, granted_at) VALUES (:c, :s, :a, :t)"
            " ON CONFLICT DO NOTHING RETURNING account_id"),
            {"c": channel, "s": found.server_id, "a": account, "t": request.app.state.clock.now()}).first()
        if added:
            _audit_access(connection, request, current, found, account, "channel_access.granted")
        connection.commit()
    return Response(status_code=204)


@router.delete("/channels/{channel}/access/{account}", operation_id="removeChannelAccess", status_code=204,
               responses=_REFUSALS)
def remove_access(channel: str, account: str, current: SessionDep, request: Request) -> Response:
    with audited(request, AuditAction.PRIVATE_CHANNEL_ACCESS_CHANGE, TargetType.ACCOUNT, account, current,
                 _server_of(request, channel)), request.app.state.engine.connect() as connection:
        found = _private_managed(connection, channel, current)
        _target_member(connection, found, account)
        removed = connection.execute(text("DELETE FROM channel_grants WHERE channel_id = :c AND account_id = :a"
                                          " RETURNING account_id"), {"c": channel, "a": account}).first()
        if removed:
            _audit_access(connection, request, current, found, account, "channel_access.removed")
        connection.commit()
    return Response(status_code=204)


def _set_creator_access(channel: str, current: CurrentSession, request: Request, *, revoked: bool) -> None:
    """A server administrator revokes or restores the creator's access (SRV-7). A creator who counts as a server
    administrator cannot be revoked (``Forbidden``; Q10d). A channel whose creator has departed has no creator
    access to change (``NotFound``; delegated, DOC-2). Setting the current state again changes nothing."""
    with request.app.state.engine.connect() as connection:
        creator_id = connection.execute(text("SELECT creator_account_id FROM channels WHERE id = :c"),
                                        {"c": channel}).scalar()
        connection.rollback()
    with audited(request, AuditAction.PRIVATE_CHANNEL_ACCESS_CHANGE, TargetType.ACCOUNT, creator_id or "",
                 current, _server_of(request, channel)), request.app.state.engine.connect() as connection:
        found, held = visible_channel(connection, channel, current, lock=True)
        if not found.private or found.creator_account_id is None:
            connection.rollback()
            raise not_found()
        if not held.is_server_administrator:
            connection.rollback()
            raise forbidden()
        creator = membership(connection, found.server_id, found.creator_account_id, lock=True)
        if revoked and creator is not None and creator.is_server_administrator:
            connection.rollback()
            raise forbidden()
        if found.creator_access_revoked != revoked:
            connection.execute(text("UPDATE channels SET creator_access_revoked = :r WHERE id = :c"),
                               {"r": revoked, "c": channel})
            _audit_access(connection, request, current, found, found.creator_account_id,
                          "channel_access.creator_revoked" if revoked else "channel_access.creator_restored")
        connection.commit()


@router.delete("/channels/{channel}/creator-access", operation_id="revokeCreatorAccess", status_code=204,
               responses=_REFUSALS)
def revoke_creator_access(channel: str, current: SessionDep, request: Request) -> Response:
    _set_creator_access(channel, current, request, revoked=True)
    return Response(status_code=204)


@router.post("/channels/{channel}/creator-access", operation_id="restoreCreatorAccess", status_code=204,
             responses=_REFUSALS)
def restore_creator_access(channel: str, current: SessionDep, request: Request) -> Response:
    _set_creator_access(channel, current, request, revoked=False)
    return Response(status_code=204)
