"""Servers: creation, listing, reading with the roster, rename, and deletion (ADM-6, ADM-7, SRV-1, SRV-2, MSG-4,
MSG-12; ADR 0020 Q3c, Q5a to Q5c, Q9b, A18a, R6h; ADR 0021 ledger write order; `01` "Server")."""

from __future__ import annotations

import unicodedata
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict
from sqlalchemy import text

from concord import inputs
from concord.access import audited, member_of
from concord.audit import AuditAction, AuditEvent, TargetType, record
from concord.auth import CurrentSession, require_session
from concord.errors import DomainError, error_responses, forbidden
from concord.events import control
from concord.ids import new_id
from concord.ledger.entry import LedgerAction

router = APIRouter(tags=["servers"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]
ServerName = Annotated[str, AfterValidator(inputs.server_name)]
ChannelName = Annotated[str, AfterValidator(inputs.channel_name)]


class ServerCreate(inputs.RequestModel):
    name: ServerName
    first_channel: ChannelName  # non-private; the frontend suggests `general` (Q9b)


class ServerRename(inputs.RequestModel):
    name: ServerName


class ServerDelete(inputs.RequestModel):
    confirm_name: str  # the typed name, checked by the backend (Q5c)


class ServerSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str


class RosterEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: str
    username: str
    display_name: str
    position: Literal["member", "administrator"]
    server_administrator: bool


class ServerDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str
    created_at: datetime
    roster: list[RosterEntry]


class ServerList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    servers: list[ServerSummary]


@router.post("/servers", operation_id="createServer", status_code=201, response_model=ServerSummary,
             responses=error_responses("unauthenticated", "forbidden", "unavailable", "internal"))
def create_server(body: ServerCreate, current: SessionDep, request: Request) -> ServerSummary:
    state = request.app.state
    now = state.clock.now()
    server, channel = new_id(), new_id()
    with state.engine.begin() as connection:
        allowed = connection.execute(text("SELECT instance_administrator FROM accounts WHERE id = :a FOR SHARE"),
                                     {"a": current.account_id}).scalar_one()
        if not allowed:  # ADM-7
            raise DomainError.named("ServerCreationForbidden")
        connection.execute(text("INSERT INTO servers (id, instance, name, created_at) VALUES (:s, :i, :n, :t)"),
                           {"s": server, "i": current.instance, "n": body.name, "t": now})
        connection.execute(text("INSERT INTO memberships (server_id, account_id, position, joined_at)"
                                " VALUES (:s, :a, 'administrator', :t)"),
                           {"s": server, "a": current.account_id, "t": now})
        connection.execute(text("INSERT INTO channels (id, server_id, name, private, creator_account_id, created_at)"
                                " VALUES (:c, :s, :n, false, :a, :t)"),
                           {"c": channel, "s": server, "n": body.first_channel, "a": current.account_id, "t": now})
        control(connection, server, "server.created", now, current.account_id, {}, current.instance)
        control(connection, server, "channel.created", now, current.account_id, {"channel": channel}, current.instance,
                {"private": False})
    return ServerSummary(id=server, name=body.name)


@router.get("/servers", operation_id="listServers", response_model=ServerList,
            responses=error_responses("unauthenticated", "unavailable", "internal"))
def list_servers(current: SessionDep, request: Request) -> ServerList:
    with request.app.state.engine.connect() as connection:
        rows = connection.execute(text(
            "SELECT s.id, s.name FROM servers s JOIN memberships m ON m.server_id = s.id"
            " WHERE m.account_id = :a AND s.instance = :i ORDER BY s.name COLLATE \"C\", s.id COLLATE \"C\""),
            {"a": current.account_id, "i": current.instance}).all()
    return ServerList(servers=[ServerSummary(id=r.id, name=r.name) for r in rows])


@router.get("/servers/{server}", operation_id="readServer", response_model=ServerDetail,
            responses=error_responses("unauthenticated", "not_found", "unavailable", "internal"))
def read_server(server: str, current: SessionDep, request: Request) -> ServerDetail:
    with request.app.state.engine.connect() as connection:
        member_of(connection, server, current)
        row = connection.execute(text("SELECT id, name, created_at FROM servers WHERE id = :s"), {"s": server}).one()
        roster = connection.execute(text(
            "SELECT a.id, a.username, a.display_name, m.position, a.instance_administrator FROM memberships m"
            " JOIN accounts a ON a.id = m.account_id WHERE m.server_id = :s ORDER BY a.username COLLATE \"C\""),
            {"s": server}).all()
    return ServerDetail(id=row.id, name=row.name, created_at=row.created_at, roster=[
        RosterEntry(account_id=r.id, username=r.username, display_name=r.display_name or r.username,
                    position=r.position, server_administrator=r.position == "administrator" or r.instance_administrator)
        for r in roster])


@router.patch("/servers/{server}", operation_id="renameServer", response_model=ServerSummary,
              responses=error_responses("unauthenticated", "forbidden", "not_found", "unavailable", "internal"))
def rename_server(server: str, body: ServerRename, current: SessionDep, request: Request) -> ServerSummary:
    with request.app.state.engine.begin() as connection:
        held = member_of(connection, server, current)
        if not held.is_server_administrator:
            raise forbidden()
        connection.execute(text("UPDATE servers SET name = :n WHERE id = :s"), {"n": body.name, "s": server})
        control(connection, server, "server.renamed", request.app.state.clock.now(), current.account_id, {},
                current.instance)
    return ServerSummary(id=server, name=body.name)


@router.delete("/servers/{server}", operation_id="deleteServer", status_code=204,
               responses=error_responses("unauthenticated", "forbidden", "not_found", "unavailable", "internal"))
def delete_server(server: str, body: ServerDelete, current: SessionDep, request: Request) -> Response:
    """Every check finishes before the ledger is touched (ADR 0021). The cascade removes the server's memberships,
    channels, grants, and invitations; messages join with `04`."""
    state = request.app.state
    with audited(request, AuditAction.SERVER_DELETE, TargetType.SERVER, server, current, server), \
            state.engine.connect() as connection:
        connection.execute(text("SELECT 1 FROM servers WHERE id = :s FOR UPDATE"), {"s": server})
        held = member_of(connection, server, current, lock=True)
        if not held.is_server_administrator:
            connection.rollback()
            raise forbidden()
        name = connection.execute(text("SELECT name FROM servers WHERE id = :s"), {"s": server}).scalar_one()
        typed = unicodedata.normalize("NFC", body.confirm_name).strip()
        if typed != name:
            connection.rollback()
            raise DomainError.named("ServerNameConfirmationMismatch")
        connection.execute(text("DELETE FROM servers WHERE id = :s"), {"s": server})
        control(connection, server, "server.deleted", state.clock.now(), current.account_id, {}, current.instance)
        record(connection, AuditEvent(AuditAction.SERVER_DELETE, TargetType.SERVER, server, current.account_id,
                                      server_id=server), state.clock)
        state.ledger_writer.write(connection, LedgerAction.SERVER_DELETE, {"server": server})
    return Response(status_code=204)
