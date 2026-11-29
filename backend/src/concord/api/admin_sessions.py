"""An instance administrator ends another account's sessions (AUTH-12; ADR 0020 A19a to A19c; `02` P41, P42).

An instance administrator may list another account's sessions (the same fields as the own-session list) and end one
or all of them, including another instance administrator's. Each ending is audited without any session value, in the
same transaction (AUD-4). A caller without the authority is refused with ``Forbidden`` (A19d, delegated, DOC-2),
changes nothing, and a "denied" record is written after the refusal. No operation here, or anywhere, sets, resets,
or recovers another account's password.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text

from concord.api.session import SessionList, SessionSummary
from concord.audit import AuditAction, AuditEvent, TargetType, record, record_denied
from concord.auth import CurrentSession, require_session
from concord.errors import error_responses, forbidden, not_found
from concord.ids import is_id
from concord.realtime import wake
from concord.sessions import IDLE_TIMEOUT

router = APIRouter(tags=["administration"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]
_LIVE = " AND absolute_deadline > :now AND last_used_at + :idle > :now"


def _account_exists(connection, account: str, instance: str) -> bool:  # noqa: ANN001
    return connection.execute(text("SELECT 1 FROM accounts WHERE id = :a AND instance = :i AND state <> 'deleted'"),
                              {"a": account, "i": instance}).first() is not None


@router.get("/accounts/{account}/sessions", operation_id="listAccountSessions", response_model=SessionList,
            responses=error_responses("unauthenticated", "forbidden", "not_found", "unavailable", "internal"))
def list_account_sessions(account: str, current: SessionDep, request: Request) -> SessionList:
    with request.app.state.engine.connect() as connection:
        allowed = connection.execute(text("SELECT instance_administrator FROM accounts WHERE id = :a"),
                                     {"a": current.account_id}).scalar_one()
        if not allowed:
            raise forbidden()
        if not _account_exists(connection, account, current.instance):
            raise not_found()
        rows = connection.execute(text(
            "SELECT id, created_at, last_used_at, client FROM sessions WHERE account_id = :a AND instance = :i" + _LIVE
            + ' ORDER BY created_at, id COLLATE "C"'),
            {"a": account, "i": current.instance, "now": request.app.state.clock.now(), "idle": IDLE_TIMEOUT}).all()
    return SessionList(sessions=[
        SessionSummary(id=r.id, created_at=r.created_at, last_used_at=r.last_used_at,
                       client=r.client or "Unknown browser", current=r.id == current.session_id) for r in rows])


def _end(request: Request, current: CurrentSession, account: str, session: str | None) -> None:
    """One transaction: the caller's authority (read under a share lock, so a revoke committing meanwhile is
    honoured), the deletion, and its record. A refusal (``Forbidden`` or ``NotFound``) rolls back and then writes
    one "denied" record for a well-formed target (R6p). Ending all sessions of an account that holds none deletes
    nothing and records nothing."""
    target_type, target = (TargetType.SESSION, session) if session else (TargetType.ACCOUNT, account)
    action = AuditAction.SESSION_END_BY_ADMINISTRATOR
    state = request.app.state

    def deny(error):  # noqa: ANN001, ANN202
        if target and is_id(target):
            record_denied(state.engine, AuditEvent(action, target_type, target, current.account_id), state.clock)
        return error

    with state.engine.connect() as connection:
        allowed = connection.execute(text("SELECT instance_administrator FROM accounts WHERE id = :a FOR SHARE"),
                                     {"a": current.account_id}).scalar_one()
        if not allowed:
            connection.rollback()
            raise deny(forbidden())
        if not _account_exists(connection, account, current.instance):
            connection.rollback()
            raise deny(not_found())
        sql = "DELETE FROM sessions WHERE account_id = :a AND instance = :i" + (" AND id = :s" if session else "")
        ended = connection.execute(text(sql + " RETURNING id"),
                                   {"a": account, "i": current.instance, "s": session}).scalars().all()
        if not ended:
            connection.rollback()
            if session:
                raise deny(not_found())
            return
        record(connection, AuditEvent(action, target_type, target, current.account_id), state.clock)
        connection.commit()
    wake(state)  # the ended sessions' sockets close now (WS-8)


@router.delete("/accounts/{account}/sessions", operation_id="endAccountSessions", status_code=204,
               responses=error_responses("unauthenticated", "forbidden", "not_found", "unavailable", "internal"))
def end_account_sessions(account: str, current: SessionDep, request: Request) -> Response:
    _end(request, current, account, None)
    return Response(status_code=204)


@router.delete("/accounts/{account}/sessions/{session}", operation_id="endAccountSession", status_code=204,
               responses=error_responses("unauthenticated", "forbidden", "not_found", "unavailable", "internal"))
def end_account_session(account: str, session: str, current: SessionDep, request: Request) -> Response:
    _end(request, current, account, session)
    return Response(status_code=204)
