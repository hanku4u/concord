"""Sign-in (AUTH-1, AUTH-2; ADR 0020 A1d, A5, A6a, A7c, A8b; `02` P7 to P11, P17, P43, P45 to P47).

The exact ``Origin`` is checked before the body is read. Then the sign-in limits for the client source and the
folded username, then the bounds (a password over 512 UTF-8 bytes cannot match and is refused unhashed), then exactly
one Argon2id verification: against the account's hash, or, for an unknown username or an account that cannot sign
in, against a fixed dummy hash. Every failure is the same ``InvalidCredentials`` body. On success the account is
locked and re-read (P46); then a weaker stored hash is rehashed, a session the request held is ended, and one new
session is issued, all in one transaction.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from concord import inputs
from concord.api.registration import Account
from concord.authlog import AuthEvent, auth_event
from concord.client_source import from_request
from concord.errors import DomainError, error_responses
from concord.security import check_exact_origin
from concord.realtime import wake
from concord.sessions import COOKIE_NAME, cookie_header, describe_client, end_presented, issue

router = APIRouter(tags=["session"])


class SignInRequest(inputs.RequestModel):
    username: str
    password: str


class SignInResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account: Account


def _origin(request: Request) -> None:
    check_exact_origin(request, request.app.state.config.origins)


def _usable(row, now) -> bool:  # noqa: ANN001
    """An account that may sign in with its stored credential: active, not restore-locked, and, for an operator
    one-time password, neither spent nor expired (P38; exactly 24 hours after issue is expired, A25's rule)."""
    if row.state != "active" or row.restore_locked:
        return False
    return not row.one_time or (not row.one_time_spent and row.expires_at is not None and now < row.expires_at)


_LOOKUP = ("SELECT a.id, a.instance, a.username, a.display_name, a.state, a.restore_locked, c.hash, c.one_time,"
           " c.one_time_spent, c.expires_at"
           " FROM accounts a JOIN instance i ON i.identity = a.instance"
           " LEFT JOIN credentials c ON c.account_id = a.id AND c.kind = 'password'")


@router.post("/sessions", operation_id="signIn", status_code=201, response_model=SignInResponse,
             dependencies=[Depends(_origin)], responses=error_responses("unauthenticated", "forbidden",
                                                                        "rate_limited", "unavailable", "internal"))
def sign_in(body: SignInRequest, request: Request, response: Response) -> SignInResponse:
    state = request.app.state
    source = from_request(request)
    try:
        state.rate_limits.sign_in(source, body.username)
    except DomainError:
        auth_event(AuthEvent.SIGN_IN_RATE_LIMITED, source=source)
        raise
    refused = DomainError.named("InvalidCredentials")
    if state.hashing.too_long(body.password):
        auth_event(AuthEvent.SIGN_IN_FAILED, source=source)
        raise refused  # cannot match any stored hash (P45); refused before hashing, like any bound
    # Read, then release the connection: no database connection is held while waiting for or running Argon2id.
    with state.engine.connect() as connection:
        row = connection.execute(text(_LOOKUP + " WHERE a.username = :u"),
                                 {"u": inputs.fold(body.username)}).one_or_none()
    if row is None or row.hash is None or not _usable(row, state.clock.now()):
        state.hashing.dummy_verify(body.password)
        auth_event(AuthEvent.SIGN_IN_FAILED, source=source, account_id=row.id if row else None)
        raise refused
    if not state.hashing.verify(row.hash, body.password):
        auth_event(AuthEvent.SIGN_IN_FAILED, source=source, account_id=row.id)
        raise refused
    rehashed = state.hashing.hash(body.password) if state.hashing.needs_rehash(row.hash) else None
    now = state.clock.now()
    with state.engine.connect() as connection:
        # P46: under the account lock, the hash and state must still be the ones verified. A password change, reset,
        # deactivation, or restore lock that committed meanwhile wins, and this sign-in is refused like any other
        # (its one verification is already spent, so its cost is unchanged).
        current = connection.execute(text(_LOOKUP + " WHERE a.id = :id FOR UPDATE OF a"),
                                     {"id": row.id}).one_or_none()
        if current is None or current.hash != row.hash or not _usable(current, now):
            connection.rollback()
            auth_event(AuthEvent.SIGN_IN_FAILED, source=source, account_id=row.id)
            raise refused
        if rehashed is not None:  # P43, in the session's transaction
            connection.execute(text("UPDATE credentials SET hash = :h WHERE account_id = :a AND kind = 'password'"),
                               {"h": rehashed, "a": row.id})
        if current.one_time:  # spent by this sign-in; the session may only change the password (P38)
            connection.execute(text("UPDATE credentials SET one_time_spent = true WHERE account_id = :a"
                                    " AND kind = 'password'"), {"a": row.id})
        end_presented(connection, request.cookies.get(COOKIE_NAME), row.instance)  # P47
        issued = issue(connection, row.id, row.instance, state.clock, now=now,
                       client=describe_client(request.headers.get("user-agent")),
                       password_change_required=bool(current.one_time))
        connection.commit()
    wake(state)  # a cap-revoked (A6a) or replaced (P47) session's sockets close now (WS-8)
    response.headers.append("Set-Cookie", cookie_header(issued, now))
    response.headers["Cache-Control"] = "no-store"
    auth_event(AuthEvent.SIGN_IN_SUCCEEDED, source=source, account_id=row.id)
    return SignInResponse(account=Account(id=row.id, username=row.username,
                                          display_name=row.display_name or row.username))
