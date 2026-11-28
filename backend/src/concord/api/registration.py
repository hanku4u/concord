"""Registration (AUTH-1, AUTH-10, AUTH-13; ADR 0020 A2a to A2c, A3, A4, Q2a, Q3a; `02` P1, P3 to P6, P45).

Cheap checks run first and in order, as dependencies that run before the body is validated against its model: the
exact ``Origin``, the registration rate limit for the client source, and the setup gate. (A body that is not JSON at
all is refused by the framework before them, unhashed and uncounted.) The body is then validated (username, the
password policy, the display name), the password hashed, and the account, credential, and first session committed
in one transaction. Username uniqueness is decided at commit by the unique index.
"""

from __future__ import annotations

from typing import Annotated

import sqlalchemy.exc
from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict
from sqlalchemy import text

from concord import inputs
from concord.authlog import AuthEvent, auth_event
from concord.client_source import from_request
from concord.errors import DomainError, error_responses
from concord.ids import new_id
from concord.security import check_exact_origin
from concord.sessions import COOKIE_NAME, cookie_header, digest, issue

router = APIRouter(tags=["session"])


class RegistrationRequest(inputs.RequestModel):
    username: Annotated[str, AfterValidator(inputs.username)]
    password: Annotated[str, AfterValidator(inputs.new_password)]
    display_name: Annotated[str, AfterValidator(inputs.display_name)] | None = None


class Account(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    username: str
    display_name: str


class RegistrationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account: Account


def _gate(request: Request) -> None:
    check_exact_origin(request, request.app.state.config.origins)
    source = from_request(request)
    try:
        request.app.state.rate_limits.registration(source)
    except DomainError:
        auth_event(AuthEvent.REGISTRATION_RATE_LIMITED, source=source)
        raise
    request.state.client_source = source
    with request.app.state.engine.connect() as connection:
        instance = connection.execute(text("SELECT identity FROM instance WHERE id = 1")).scalar_one_or_none()
    if instance is None:
        raise DomainError.named("SetupRequired")
    request.state.instance = instance


@router.post("/registrations", operation_id="register", status_code=201, response_model=RegistrationResponse,
             dependencies=[Depends(_gate)],
             responses=error_responses("forbidden", "conflict", "rate_limited", "unavailable", "internal"))
def register(body: RegistrationRequest, request: Request, response: Response) -> RegistrationResponse:
    state = request.app.state
    stored = state.hashing.hash(body.password)
    account_id = new_id()
    now = state.clock.now()
    instance = request.state.instance
    with state.engine.connect() as connection:
        try:
            connection.execute(text(
                "INSERT INTO accounts (id, instance, username, display_name, created_at)"
                " VALUES (:id, :i, :u, :d, :at)"),
                {"id": account_id, "i": instance, "u": body.username, "d": body.display_name, "at": now})
        except sqlalchemy.exc.IntegrityError as exc:
            connection.rollback()
            if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "accounts_username_key":
                raise DomainError.named("UsernameAlreadyTaken") from None
            raise
        connection.execute(text(
            "INSERT INTO credentials (account_id, kind, hash, created_at) VALUES (:a, 'password', :h, :at)"),
            {"a": account_id, "h": stored, "at": now})
        # A session the request already holds is replaced, as at sign-in (P4, P47).
        held = request.cookies.get(COOKIE_NAME)
        if held and held.isascii():
            connection.execute(text("DELETE FROM sessions WHERE credential_digest = :d AND instance = :i"),
                               {"d": digest(held), "i": instance})
        issued = issue(connection, account_id, instance, state.clock, now=now)
        connection.commit()
    response.headers.append("Set-Cookie", cookie_header(issued, now))
    response.headers["Cache-Control"] = "no-store"
    auth_event(AuthEvent.REGISTRATION_SUCCEEDED, source=request.state.client_source, account_id=account_id)
    return RegistrationResponse(account=Account(id=account_id, username=body.username,
                                                display_name=body.display_name or body.username))
