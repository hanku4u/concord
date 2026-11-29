"""The account's own profile: changing its display name (`01` "Account, username, and display name"; ADR 0020 Q3a,
Q3b). Only the account itself may change it, so the operation has no account parameter; an empty value restores the
username default (delegated, DOC-2). The username never changes (Q2c)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text

from concord import inputs
from concord.api.registration import Account
from concord.auth import CurrentSession, require_session
from concord.authlog import AuthEvent, auth_event
from concord.client_source import from_request
from concord.errors import DomainError, error_responses, not_found
from concord.ledger.entry import LedgerAction
from concord.memberships import depart, servers_left_without_administrator
from concord.sessions import clearing_cookie_header

router = APIRouter(tags=["account"])


class ProfileChange(inputs.RequestModel):
    display_name: str


@router.patch("/account", operation_id="changeOwnDisplayName", response_model=Account,
              responses=error_responses("unauthenticated", "forbidden", "unavailable", "internal"))
def change_display_name(body: ProfileChange, request: Request,
                   current: Annotated[CurrentSession, Depends(require_session)]) -> Account:
    # An empty value restores the default; anything else, whitespace-only included, must pass Q3b.
    value = None if body.display_name == "" else inputs.display_name_value(body.display_name)
    with request.app.state.engine.begin() as connection:
        connection.execute(text("UPDATE accounts SET display_name = :d WHERE id = :a"),
                           {"d": value, "a": current.account_id})
    return Account(id=current.account_id, username=current.username, display_name=value or current.username)


class AccountDeletion(inputs.RequestModel):
    password: str


def _deletion_gate(request: Request, current: Annotated[CurrentSession, Depends(require_session)]) -> CurrentSession:
    request.app.state.rate_limits.password_reentry(current.username)  # ADR 0021, before the body and any hashing
    return current


@router.delete("/account", operation_id="deleteOwnAccount", status_code=204,
               responses=error_responses("unauthenticated", "forbidden", "conflict", "rate_limited", "unavailable",
                                         "internal"))
def delete_account(body: AccountDeletion, request: Request,
                   current: Annotated[CurrentSession, Depends(_deletion_gate)]) -> Response:
    """The account deletes itself after re-entering its password (ADR 0020 Q15a to Q15c; MSG-13). Refused while it
    holds instance-administrator authority (ADM-8) or is the sole member administrator of any server (ADM-9). Ends
    every membership (invalidating its unaccepted invitations, SRV-14), removes sessions and credentials, clears the
    display name, keeps the row so the username is never reused, and commits with a ledger entry. Messages kept as
    "Deleted account", read-only DMs (Q15d), and agent acknowledgements (AGT-23) join with `04` and `09`."""
    state = request.app.state
    incorrect = DomainError.named("CurrentPasswordIncorrect")
    _hash = text("SELECT hash FROM credentials WHERE account_id = :a AND kind = 'password'")
    with state.engine.connect() as connection:
        stored = connection.execute(_hash, {"a": current.account_id}).scalar_one_or_none()
    if stored is None or not state.hashing.verify(stored, body.password):
        auth_event(AuthEvent.ACCOUNT_DELETION_REFUSED, source=from_request(request), account_id=current.account_id)
        raise incorrect
    with state.engine.connect() as connection:
        # The global lock order: the account's servers first (identifier order), then the account row.
        left = servers_left_without_administrator(connection, current.account_id, departing=True)
        account = connection.execute(text("SELECT instance_administrator FROM accounts WHERE id = :a FOR UPDATE"),
                                     {"a": current.account_id}).one()
        committed = connection.execute(_hash, {"a": current.account_id}).scalar_one_or_none()
        if committed != stored and (committed is None or not state.hashing.verify(committed, body.password)):
            connection.rollback()  # a password change committed meanwhile; the presented password is now stale
            auth_event(AuthEvent.ACCOUNT_DELETION_REFUSED, source=from_request(request), account_id=current.account_id)
            raise incorrect
        if account.instance_administrator:
            connection.rollback()
            raise DomainError.named("InstanceAdministratorDeletionForbidden")
        if left:
            connection.rollback()
            raise DomainError.named("ServerRequiresAdministrator")
        now = state.clock.now()
        from concord.events import control

        servers = connection.execute(text("SELECT server_id FROM memberships WHERE account_id = :a"
                                          " ORDER BY server_id COLLATE \"C\""),
                                     {"a": current.account_id}).scalars().all()
        for server in servers:
            depart(connection, server, current.account_id, now)
        for server in servers:  # stream rows last, in a stable order
            control(connection, server, "membership.left", now, current.account_id, {"account": current.account_id},
                    current.instance)
        connection.execute(text("DELETE FROM sessions WHERE account_id = :a"), {"a": current.account_id})
        connection.execute(text("DELETE FROM credentials WHERE account_id = :a"), {"a": current.account_id})
        connection.execute(text("UPDATE accounts SET state = 'deleted', display_name = NULL WHERE id = :a"),
                           {"a": current.account_id})
        state.ledger_writer.write(connection, LedgerAction.ACCOUNT_DELETE, {"account": current.account_id})
    response = Response(status_code=204)
    response.headers["Set-Cookie"] = clearing_cookie_header()
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/accounts/by-username/{username}", operation_id="resolveAccount", response_model=Account,
            responses=error_responses("unauthenticated", "not_found", "rate_limited", "unavailable", "internal"))
def resolve_account(username: str, request: Request,
                    current: Annotated[CurrentSession, Depends(require_session)]) -> Account:
    """One exact username, after Q2a's folding, to its account (UI-7; ADR 0027): no prefix, partial, or bulk lookup,
    no content, no authority. An unknown or deleted account is ``NotFound``. Every resolution counts against the
    conversation-start limit (ADR 0021), so it enumerates no faster than starting conversations."""
    state = request.app.state
    state.rate_limits.conversation_start(current.account_id)
    with state.engine.connect() as connection:
        row = connection.execute(text(
            "SELECT id, username, COALESCE(display_name, username) AS display_name FROM accounts"
            " WHERE username = :u AND instance = :i AND state <> 'deleted'"),
            {"u": inputs.fold(username), "i": current.instance}).one_or_none()
    if row is None:
        raise not_found()
    return Account(id=row.id, username=row.username, display_name=row.display_name)
