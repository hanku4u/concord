"""The current session: read, sign-out, and the account's own session list (`02` P13 to P15, P21, P22, P44; ADR
0020 A6b, A6c; ADR 0021 A1d).

Every response that clears the cookie or returns the CSRF token carries ``Cache-Control: no-store`` (P22).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from concord import __version__
from concord.api.registration import Account
from concord.auth import CurrentSession, authenticate, require_any_session, require_session
from concord.authlog import AuthEvent, auth_event
from concord.realtime import wake
from concord.client_source import from_request
from concord.errors import error_responses, not_found
from concord.security import check_csrf, csrf_token
from concord.sessions import IDLE_TIMEOUT, clearing_cookie_header

router = APIRouter(tags=["session"])
SessionDep = Annotated[CurrentSession, Depends(require_session)]
AnySessionDep = Annotated[CurrentSession, Depends(require_any_session)]
_LIVE = " AND absolute_deadline > :now AND last_used_at + :idle > :now"  # past either deadline is no session


class SessionRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account: Account
    csrf_token: str
    # Whether the account acknowledged the DM-access notice (ADR 0020 R6e).
    dm_notice_acknowledged: bool
    # A session opened with an operator one-time password: only this read, sign-out, and the password change (P38).
    password_change_required: bool
    release_version: str
    # The caller's own instance-administrator authority, read on every request (UI-1; ADM-8). The host uses it to
    # offer server creation and the administration pages; every action is still authorized by the server.
    instance_administrator: bool


class SessionSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    created_at: datetime
    last_used_at: datetime
    client: str
    current: bool


class SessionList(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sessions: list[SessionSummary]


def _account_flags(request: Request, current: CurrentSession) -> tuple[bool, bool]:
    """The DM-notice acknowledgement (R6e) and the instance-administrator authority (UI-1), from current state."""
    with request.app.state.engine.connect() as connection:
        row = connection.execute(text("SELECT dm_notice_acknowledged_at IS NOT NULL AS acknowledged,"
                                      " instance_administrator FROM accounts WHERE id = :a"),
                                 {"a": current.account_id}).one()
    return row.acknowledged, row.instance_administrator


@router.get("/session", operation_id="readSession", response_model=SessionRead,
            responses=error_responses("unauthenticated", "unavailable", "internal"))
def read_session(current: AnySessionDep, request: Request, response: Response) -> SessionRead:
    response.headers["Cache-Control"] = "no-store"
    acknowledged, administrator = _account_flags(request, current)
    return SessionRead(
        account=Account(id=current.account_id, username=current.username, display_name=current.display_name),
        csrf_token=csrf_token(request.app.state.csrf_secret, current.session_id),
        dm_notice_acknowledged=acknowledged,
        password_change_required=current.password_change_required,
        release_version=__version__,
        instance_administrator=administrator,
    )


@router.delete("/session", operation_id="signOut", status_code=204,
               responses=error_responses("forbidden", "unavailable", "internal"))
def sign_out(request: Request) -> Response:
    """Ends the current session; idempotent (P14). A live session needs its CSRF token; a dead one changes nothing
    and needs none."""
    current = authenticate(request, record_use=False)
    if current is not None:
        check_csrf(request, request.app.state.csrf_secret, current.session_id)
        with request.app.state.engine.begin() as connection:
            connection.execute(text("DELETE FROM sessions WHERE id = :id"), {"id": current.session_id})
        wake(request.app.state)  # its sockets close now, not at the next tick (WS-8)
        auth_event(AuthEvent.SIGN_OUT, source=from_request(request), account_id=current.account_id)
    response = Response(status_code=204)
    response.headers["Set-Cookie"] = clearing_cookie_header()
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/account/sessions", operation_id="listOwnSessions", response_model=SessionList,
            responses=error_responses("unauthenticated", "unavailable", "internal"))
def list_sessions(current: SessionDep, request: Request) -> SessionList:
    with request.app.state.engine.connect() as connection:
        rows = connection.execute(text(
            "SELECT id, created_at, last_used_at, client FROM sessions WHERE account_id = :a AND instance = :i" + _LIVE
            + ' ORDER BY created_at, id COLLATE "C"'),
            {"a": current.account_id, "i": current.instance, "now": request.app.state.clock.now(),
             "idle": IDLE_TIMEOUT}).all()
    return SessionList(sessions=[
        SessionSummary(id=r.id, created_at=r.created_at, last_used_at=r.last_used_at,
                       client=r.client or "Unknown browser", current=r.id == current.session_id) for r in rows])


@router.delete("/account/sessions/{session}", operation_id="endOwnSession", status_code=204,
               responses=error_responses("unauthenticated", "forbidden", "not_found", "unavailable", "internal"))
def end_session(session: str, current: SessionDep, request: Request) -> Response:
    """Ends one of the account's own sessions ("sign out everywhere else", A6c). Another account's session, or one
    that does not exist, is ``NotFound`` (R6h)."""
    with request.app.state.engine.begin() as connection:
        ended = connection.execute(text(
            "DELETE FROM sessions WHERE id = :id AND account_id = :a AND instance = :i" + _LIVE + " RETURNING id"),
            {"id": session, "a": current.account_id, "i": current.instance, "now": request.app.state.clock.now(),
             "idle": IDLE_TIMEOUT}).scalar_one_or_none()
    if ended is None:
        raise not_found()
    wake(request.app.state)  # WS-8
    auth_event(AuthEvent.SESSION_REVOKED, source=from_request(request), account_id=current.account_id)
    return Response(status_code=204)
