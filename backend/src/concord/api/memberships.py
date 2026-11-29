"""Leaving, removal, appointment, demotion, and recovery (ADM-9 to ADM-12, ADM-14, ADM-15; ADR 0020 Q6e, Q11c to
Q11g, R2a to R2g, R6f, R6g, R6h, A18a; ADR 0021 ADM-15, ADM-15a; `01` stage 4; `03` stage 2)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Connection, text

from concord import inputs
from concord.access import audited, member_of
from concord.audit import AuditAction, AuditEvent, TargetType, record
from concord.auth import CurrentSession, require_session
from concord.domain import membership
from concord.errors import DomainError, error_responses, forbidden, not_found
from concord.events import control
from concord.memberships import administrators, depart, leaves_none, lock_server

router = APIRouter(tags=["memberships"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]
_REFUSALS = error_responses("unauthenticated", "forbidden", "not_found", "conflict", "unavailable", "internal")


class Appointment(inputs.RequestModel):
    account: str


class RecoveryPick(inputs.RequestModel):
    account: str  # the member to make Administrator; the caller's own identifier is the self-join (ADM-14, ADM-15a)


class RecoveryMember(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: str
    username: str
    display_name: str


class RecoveryMembers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    members: list[RecoveryMember]


class ServerRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str


class ServersNeedingRecovery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    servers: list[ServerRef]


def _require_administrator(connection: Connection, server: str, current: CurrentSession):  # noqa: ANN202
    lock_server(connection, server)
    held = member_of(connection, server, current, lock=True)
    if not held.is_server_administrator:
        connection.rollback()
        raise forbidden()
    return held


@router.delete("/servers/{server}/membership", operation_id="leaveServer", status_code=204, responses=_REFUSALS)
def leave_server(server: str, current: SessionDep, request: Request) -> Response:
    """The member leaves (ADM-12); refused under ADM-9. Not audited (A18a lists removals, not leaving)."""
    state = request.app.state
    with state.engine.connect() as connection:
        lock_server(connection, server)
        member_of(connection, server, current, lock=True)
        if leaves_none(connection, server, current.account_id, departing=True):
            connection.rollback()
            raise DomainError.named("ServerRequiresAdministrator")
        depart(connection, server, current.account_id, state.clock.now())
        control(connection, server, "membership.left", state.clock.now(), current.account_id,
                {"account": current.account_id}, current.instance)
        connection.commit()
    return Response(status_code=204)


@router.delete("/servers/{server}/members/{account}", operation_id="removeMember", status_code=204,
               responses=_REFUSALS)
def remove_member(server: str, account: str, current: SessionDep, request: Request) -> Response:
    """A server administrator removes another member, without a reason (ADM-12). A non-administrator, or an
    administrator removing themselves, gets ``MemberRemovalForbidden`` (R6f); a non-member target ``NotAMember``."""
    state = request.app.state
    with audited(request, AuditAction.MEMBER_REMOVE, TargetType.ACCOUNT, account, current, server), \
            state.engine.connect() as connection:
        lock_server(connection, server)
        held = member_of(connection, server, current, lock=True)
        if not held.is_server_administrator or account == current.account_id:
            connection.rollback()
            raise DomainError.named("MemberRemovalForbidden")
        if membership(connection, server, account, lock=True) is None:
            connection.rollback()
            raise DomainError.named("NotAMember")
        if leaves_none(connection, server, account, departing=True):
            connection.rollback()
            raise DomainError.named("ServerRequiresAdministrator")
        depart(connection, server, account, state.clock.now())
        control(connection, server, "membership.removed", state.clock.now(), current.account_id, {"account": account},
                current.instance)
        record(connection, AuditEvent(AuditAction.MEMBER_REMOVE, TargetType.ACCOUNT, account, current.account_id,
                                      server_id=server), state.clock)
        connection.commit()
    return Response(status_code=204)


@router.post("/servers/{server}/administrators", operation_id="appointAdministrator", status_code=204,
             responses=_REFUSALS)
def appoint(server: str, body: Appointment, current: SessionDep, request: Request) -> Response:
    """Takes effect at once, with no acceptance step (R2a). Appointing a member who already holds Administrator
    changes nothing and is not audited (delegated, DOC-2)."""
    state = request.app.state
    with audited(request, AuditAction.ROLE_APPOINT, TargetType.ACCOUNT, body.account, current, server), \
            state.engine.connect() as connection:
        _require_administrator(connection, server, current)
        target = membership(connection, server, body.account, lock=True)
        if target is None:
            connection.rollback()
            raise DomainError.named("NotAMember")
        changed = connection.execute(text(
            "UPDATE memberships SET position = 'administrator' WHERE server_id = :s AND account_id = :a"
            " AND position <> 'administrator' RETURNING account_id"), {"s": server, "a": body.account}).first()
        if changed:
            control(connection, server, "role.appointed", state.clock.now(), current.account_id,
                    {"account": body.account}, current.instance)
            record(connection, AuditEvent(AuditAction.ROLE_APPOINT, TargetType.ACCOUNT, body.account,
                                          current.account_id, server_id=server), state.clock)
        connection.commit()
    return Response(status_code=204)


@router.delete("/servers/{server}/administrators/{account}", operation_id="demoteAdministrator", status_code=204,
               responses=_REFUSALS)
def demote(server: str, account: str, current: SessionDep, request: Request) -> Response:
    """Self-demotion and demotion of the creator are allowed (R6g); refused under ADM-9. A target already holding
    Member, including a member instance administrator, changes nothing and is not audited (Q11c)."""
    state = request.app.state
    with audited(request, AuditAction.ROLE_DEMOTE, TargetType.ACCOUNT, account, current, server), \
            state.engine.connect() as connection:
        _require_administrator(connection, server, current)
        target = membership(connection, server, account, lock=True)
        if target is None:
            connection.rollback()
            raise DomainError.named("NotAMember")
        if target.position.name == "ADMINISTRATOR" and leaves_none(connection, server, account, demoting=True):
            connection.rollback()
            raise DomainError.named("ServerRequiresAdministrator")
        changed = connection.execute(text(
            "UPDATE memberships SET position = 'member' WHERE server_id = :s AND account_id = :a"
            " AND position = 'administrator' RETURNING account_id"), {"s": server, "a": account}).first()
        if changed:
            control(connection, server, "role.demoted", state.clock.now(), current.account_id, {"account": account},
                    current.instance)
            record(connection, AuditEvent(AuditAction.ROLE_DEMOTE, TargetType.ACCOUNT, account,
                                          current.account_id, server_id=server), state.clock)
        connection.commit()
    return Response(status_code=204)


# Recovery (ADM-11, ADM-14, ADM-15, ADM-15a).

def _is_instance_administrator(connection: Connection, current: CurrentSession) -> bool:
    return bool(connection.execute(text("SELECT instance_administrator FROM accounts WHERE id = :a FOR SHARE"),
                                   {"a": current.account_id}).scalar_one())


def _recovery_caller(connection: Connection, server: str, current: CurrentSession) -> None:
    """An instance administrator, member or not. Anyone else gets ``NotFound`` if not a member, else ``Forbidden``
    (R6h)."""
    exists = connection.execute(text("SELECT 1 FROM servers WHERE id = :s AND instance = :i"),
                                {"s": server, "i": current.instance}).first()
    if not exists:
        raise not_found()
    if _is_instance_administrator(connection, current):
        return
    if membership(connection, server, current.account_id) is None:
        raise not_found()
    raise forbidden()


def _usable(connection: Connection, account: str) -> bool:
    return bool(connection.execute(text("SELECT state = 'active' AND NOT restore_locked FROM accounts WHERE id = :a"
                                        " FOR SHARE"), {"a": account}).scalar())


@router.get("/admin/servers-needing-recovery", operation_id="listServersNeedingRecovery",
            response_model=ServersNeedingRecovery, responses=_REFUSALS)
def servers_needing_recovery(current: SessionDep, request: Request) -> ServersNeedingRecovery:
    """Servers with no usable member administrator, by name and identifier only (R2c; ADM-15)."""
    with request.app.state.engine.connect() as connection:
        if not _is_instance_administrator(connection, current):
            raise forbidden()
        rows = connection.execute(text(
            "SELECT s.id, s.name FROM servers s WHERE s.instance = :i AND NOT EXISTS ("
            " SELECT 1 FROM memberships m JOIN accounts a ON a.id = m.account_id WHERE m.server_id = s.id"
            " AND (m.position = 'administrator' OR a.instance_administrator)"
            " AND a.state = 'active' AND NOT a.restore_locked) ORDER BY s.name COLLATE \"C\", s.id COLLATE \"C\""),
            {"i": current.instance}).all()
    return ServersNeedingRecovery(servers=[ServerRef(id=r.id, name=r.name) for r in rows])


@router.get("/servers/{server}/recovery/members", operation_id="listRecoveryMembers", response_model=RecoveryMembers,
            responses=_REFUSALS)
def recovery_members(server: str, current: SessionDep, request: Request) -> RecoveryMembers:
    """The current members by display name and username only, with no content (R2c)."""
    with request.app.state.engine.connect() as connection:
        _recovery_caller(connection, server, current)
        if administrators(connection, server, usable_only=True):
            raise DomainError.named("RecoveryNotRequired")
        rows = connection.execute(text(
            "SELECT a.id, a.username, a.display_name FROM memberships m JOIN accounts a ON a.id = m.account_id"
            " WHERE m.server_id = :s ORDER BY a.username COLLATE \"C\""), {"s": server}).all()
    return RecoveryMembers(members=[RecoveryMember(account_id=r.id, username=r.username,
                                                   display_name=r.display_name or r.username) for r in rows])


@router.post("/servers/{server}/recovery", operation_id="recoverServer", status_code=204, responses=_REFUSALS)
def recover(server: str, body: RecoveryPick, current: SessionDep, request: Request) -> Response:
    """The precondition and the pick's usability are read under the server lock, in the recovery's own transaction,
    so a reactivation or deactivation that commits first is honoured (ADM-15, ADM-15a)."""
    state = request.app.state
    with audited(request, AuditAction.SERVER_RECOVERY, TargetType.SERVER, server, current, server), \
            state.engine.connect() as connection:
        lock_server(connection, server)  # the global lock order: the server before any account row
        try:
            _recovery_caller(connection, server, current)
        except DomainError:
            connection.rollback()
            raise
        if administrators(connection, server, usable_only=True):
            connection.rollback()
            raise DomainError.named("RecoveryNotRequired")
        members = list(connection.execute(text("SELECT account_id FROM memberships WHERE server_id = :s FOR UPDATE"),
                                          {"s": server}).scalars())
        usable_members = [m for m in members if _usable(connection, m)]
        now = state.clock.now()
        if body.account == current.account_id and current.account_id not in members:
            if usable_members:  # a self-join only when no member is usable (ADM-14; ADM-15a)
                connection.rollback()
                raise DomainError.named("RecoveryTargetUnusable")
            connection.execute(text("INSERT INTO memberships (server_id, account_id, position, joined_at)"
                                    " VALUES (:s, :a, 'administrator', :t)"),
                               {"s": server, "a": current.account_id, "t": now})
        else:
            if body.account not in members:
                connection.rollback()
                raise DomainError.named("NotAMember")
            if body.account not in usable_members:
                connection.rollback()
                raise DomainError.named("RecoveryTargetUnusable")
            connection.execute(text("UPDATE memberships SET position = 'administrator' WHERE server_id = :s"
                                    " AND account_id = :a"), {"s": server, "a": body.account})
        control(connection, server, "server.recovered", now, current.account_id, {"account": body.account},
                current.instance)
        record(connection, AuditEvent(AuditAction.SERVER_RECOVERY, TargetType.SERVER, server, current.account_id,
                                      server_id=server), state.clock)
        connection.commit()
    return Response(status_code=204)
