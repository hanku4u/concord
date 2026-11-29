"""Authenticating a request by its session cookie (AUTH-2, AUTH-6, AUTH-8; ADR 0020 A21b, A25, A26; `02` P17 to P21).

Every request reads PostgreSQL: no cache can delay a revocation (P18). A session is refused at exactly its absolute
deadline or at exactly its last use plus 7 days (A25), and an account that is not active or is restore-locked has no
usable session. An authenticated HTTP request is authenticated use, so it resets the idle window and never the
absolute deadline (A26). A refused session's row is deleted when presented, which is part of A14's cleanup.
State-changing requests must carry the session's derived CSRF token (P21).
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request
from sqlalchemy import text

from concord.authlog import AuthCause, AuthEvent, auth_event
from concord.client_source import from_request
from concord.errors import DomainError
from concord.security import check_csrf
from concord.sessions import COOKIE_NAME, IDLE_TIMEOUT, digest


@dataclass(frozen=True)
class CurrentSession:
    session_id: str
    account_id: str
    instance: str
    username: str
    display_name: str
    password_change_required: bool = False


_READ = text(
    "SELECT s.id, s.account_id, s.instance, s.absolute_deadline, s.last_used_at, s.password_change_required,"
    " a.username, a.display_name,"
    " a.state, a.restore_locked FROM sessions s JOIN accounts a ON a.id = s.account_id AND a.instance = s.instance"
    " JOIN instance i ON i.identity = s.instance WHERE s.credential_digest = :d")


def authenticate(request: Request, *, record_use: bool = True) -> CurrentSession | None:
    """The live session the cookie names, or None, logging the cause server-side only (A11). Never raises for a
    bad cookie. With ``record_use`` the request counts as authenticated use; a caller that must still check the CSRF
    token records use only after it passes (``record``)."""
    state = request.app.state
    cookie = request.cookies.get(COOKIE_NAME)

    def refuse(cause: AuthCause) -> None:
        auth_event(AuthEvent.SESSION_REFUSED, source=from_request(request), cause=cause)

    if not cookie or not cookie.isascii():
        refuse(AuthCause.SESSION_MISSING)
        return None
    now = state.clock.now()
    with state.engine.begin() as connection:
        row = connection.execute(_READ, {"d": digest(cookie)}).one_or_none()
        if row is None:
            refuse(AuthCause.SESSION_MISSING)
            return None
        if now >= row.absolute_deadline or now >= row.last_used_at + IDLE_TIMEOUT:
            connection.execute(text("DELETE FROM sessions WHERE id = :id"), {"id": row.id})
            refuse(AuthCause.SESSION_EXPIRED)
            return None
        if row.state != "active" or row.restore_locked:
            refuse(AuthCause.ACCOUNT_UNUSABLE)
            return None
    current = CurrentSession(row.id, row.account_id, row.instance, row.username, row.display_name or row.username,
                             row.password_change_required)
    if record_use:
        record(request, current)
    return current


def record(request: Request, current: CurrentSession) -> None:
    """Authenticated use: resets the idle window, never the absolute deadline (A26)."""
    with request.app.state.engine.begin() as connection:
        connection.execute(text("UPDATE sessions SET last_used_at = :now WHERE id = :id"),
                           {"now": request.app.state.clock.now(), "id": current.session_id})


def require_any_session(request: Request) -> CurrentSession:
    """A FastAPI dependency: the request's session, including a password-change-required one, and its CSRF token
    on a state-changing method. Only the session read and the password change use it directly (P38). A request
    refused for its token is not authenticated use."""
    current = authenticate(request, record_use=False)
    if current is None:
        raise DomainError.named("SessionRequired")
    check_csrf(request, request.app.state.csrf_secret, current.session_id)
    record(request, current)
    request.state.session = current
    return current


def require_session(request: Request) -> CurrentSession:
    """The default dependency: refuses a password-change-required session with ``PasswordChangeRequired`` (P38)."""
    current = require_any_session(request)
    if current.password_change_required:
        raise DomainError.named("PasswordChangeRequired")
    return current
