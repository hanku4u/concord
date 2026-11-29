"""A known-password change (AUTH-9, AUTH-11, MSG-12; ADR 0020 A15a to A15d, A7d, M4i; ADR 0021; `02` P23, P45 to
P48; the HTTP shape is A15f's, delegated, DOC-2).

Order: the session and its CSRF token, then the re-entry limit for the account's username (ADR 0021), then the new
password's policy, then one verification of the current password and the new hash, outside any transaction. Then,
under the account lock (P46), the current password is re-verified if another change committed meanwhile, and in one
transaction the hash is replaced, every other session is ended, this session's row is replaced (new identifier and
credential, same creation time and absolute deadline, so the CSRF token rotates), and the audit record is written;
it commits through the ledger writer with a password-change entry (account and time only). The client re-reads the
session for its new token.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator
from sqlalchemy import text

from concord import inputs
from concord.audit import AuditAction, AuditEvent, TargetType, record
from concord.auth import CurrentSession, require_any_session
from concord.authlog import AuthEvent, auth_event
from concord.client_source import from_request
from concord.errors import DomainError, error_responses
from concord.ledger.entry import LedgerAction
from concord.sessions import cookie_header, replace

router = APIRouter(tags=["account"])


class PasswordChange(inputs.RequestModel):
    current_password: str
    new_password: Annotated[str, AfterValidator(inputs.new_password)]


def _gate(request: Request, current: Annotated[CurrentSession, Depends(require_any_session)]) -> CurrentSession:
    request.app.state.rate_limits.password_reentry(current.username)  # before the body's policy and any hashing
    return current


@router.post("/account/password", operation_id="changePassword", status_code=204,
             responses=error_responses("unauthenticated", "forbidden", "rate_limited", "unavailable", "internal"))
def change_password(body: PasswordChange, request: Request,
                    current: Annotated[CurrentSession, Depends(_gate)]) -> Response:
    state = request.app.state
    incorrect = DomainError.named("CurrentPasswordIncorrect")
    if state.hashing.too_long(body.current_password):
        auth_event(AuthEvent.PASSWORD_CHANGE_REFUSED, source=from_request(request), account_id=current.account_id)
        raise incorrect
    with state.engine.connect() as connection:
        credential = connection.execute(text(
            "SELECT hash, one_time, expires_at FROM credentials WHERE account_id = :a AND kind = 'password'"),
            {"a": current.account_id}).one_or_none()
    stored = credential.hash if credential else None
    # A one-time password is the current password until it expires (P38); after that it matches nothing.
    expired = credential is not None and credential.one_time and state.clock.now() >= credential.expires_at
    if stored is None or expired:
        state.hashing.dummy_verify(body.current_password)
        auth_event(AuthEvent.PASSWORD_CHANGE_REFUSED, source=from_request(request), account_id=current.account_id)
        raise incorrect
    if not state.hashing.verify(stored, body.current_password):
        auth_event(AuthEvent.PASSWORD_CHANGE_REFUSED, source=from_request(request), account_id=current.account_id)
        raise incorrect
    new_hash = state.hashing.hash(body.new_password)
    now = state.clock.now()
    hub = getattr(state, "hub", None)
    with state.engine.connect() as connection:
        usable = connection.execute(text("SELECT state = 'active' AND NOT restore_locked FROM accounts WHERE id = :a"
                                         " FOR UPDATE"), {"a": current.account_id}).scalar_one()
        committed = connection.execute(text(
            "SELECT hash FROM credentials WHERE account_id = :a AND kind = 'password'"),
            {"a": current.account_id}).scalar_one_or_none()
        if committed != stored and (committed is None or not state.hashing.verify(committed, body.current_password)):
            connection.rollback()  # another change committed first and the presented password is now stale (T57)
            auth_event(AuthEvent.PASSWORD_CHANGE_REFUSED, source=from_request(request), account_id=current.account_id)
            raise incorrect
        # Lock this session's row too: a sign-out or session-list delete that lands now either ends it first (and
        # this change is refused) or waits and then finds the replaced row gone, never the renewed one surviving.
        live = connection.execute(text("SELECT 1 FROM sessions WHERE id = :s FOR UPDATE"),
                                  {"s": current.session_id}).first()
        if live is None or not usable:  # ended meanwhile, or the account was deactivated or restore-locked
            connection.rollback()
            raise DomainError.named("SessionRequired")
        connection.execute(text("UPDATE credentials SET hash = :h, one_time = false, one_time_spent = false,"
                                " expires_at = NULL WHERE account_id = :a AND kind = 'password'"),
                           {"h": new_hash, "a": current.account_id})
        connection.execute(text("DELETE FROM sessions WHERE account_id = :a AND id <> :s"),
                           {"a": current.account_id, "s": current.session_id})
        issued = replace(connection, current.session_id, now)
        if issued is None:
            connection.rollback()
            raise DomainError.named("SessionRequired")
        record(connection, AuditEvent(AuditAction.OWN_PASSWORD_CHANGE, TargetType.ACCOUNT, current.account_id,
                                      current.account_id), state.clock)
        if hub is not None:  # every check has passed: label before commit, so its sockets close "renewed" (P48)
            hub.session_renewed(current.session_id)
        try:
            state.ledger_writer.write(connection, LedgerAction.PASSWORD_CHANGE, {"account": current.account_id})
        except Exception:
            if hub is not None:
                hub.forget_renewal(current.session_id)
            raise
    auth_event(AuthEvent.PASSWORD_CHANGED, source=from_request(request), account_id=current.account_id)

    response = Response(status_code=204)
    response.headers["Set-Cookie"] = cookie_header(issued, now)
    response.headers["Cache-Control"] = "no-store"
    return response
