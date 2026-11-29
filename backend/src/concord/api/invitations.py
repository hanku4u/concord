"""Invitations: issuance, the administrators' listing, revocation, and acceptance (SRV-10 to SRV-14, AUTH-14; ADR
0020 Q7a to Q7l, R6h; `01` "Membership and invitation"; `03` stage 4).

- The code is 16 CSPRNG bytes, base64url without padding (22 characters; SRV-12's encoding, delegated, D4). It is
  returned once, as a bare value and as a link carrying it in the URL fragment (Q7d); only its SHA-256 digest is
  stored (Q7c), and no log, error body, or audit record ever carries it.
- Acceptance is rate limited by source and by account first, so every attempt counts, an unknown or malformed code
  included (Q7g; `01` T94); a body that is not a JSON object with one string `code` is a malformed request, refused
  before the limit like any malformed body, not a malformed code. A refused acceptance consumes nothing (Q7f). Of two
  racing acceptances, the first to commit wins: the invitation row is locked under the server lock, and the
  accepting account must still be usable under its own share lock (the global lock order in ``access.py``).
- Outcomes are logged without the code or its digest (`06` P34): issued, accepted, each refusal, and rate-limited,
  with the account, the source, and the invitation identifier where known.
- An invitation issued at T is valid before T + 24 hours and expired at exactly T + 24 hours (SRV-11).
"""

from __future__ import annotations

import base64
import hashlib
import logging
import secrets
from datetime import datetime, timedelta
from typing import Annotated

import sqlalchemy.exc
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from concord import inputs
from concord.access import member_of
from concord.auth import CurrentSession, require_session
from concord.client_source import from_request
from concord.domain import membership
from concord.errors import DomainError, error_responses, forbidden, not_found
from concord.ids import new_id

router = APIRouter(tags=["invitations"])
log = logging.getLogger("concord.invitations")
SessionDep = Annotated[CurrentSession, Depends(require_session)]
LIFETIME = timedelta(hours=24)
LINK_PATH = "/join"  # the frontend's acceptance page; the code follows `#` (Q7d; path delegated, DOC-2)


def _event(event: str, *, account: str, source: str | None = None, invitation: str | None = None,
           outcome: str | None = None) -> None:
    log.info("invitation event=%s account=%s source=%s invitation=%s%s", event, account, source or "-",
             invitation or "-", f" outcome={outcome}" if outcome else "")
_REFUSALS = error_responses("unauthenticated", "forbidden", "not_found", "conflict", "rate_limited", "unavailable",
                            "internal")


def new_code() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(16)).rstrip(b"=").decode("ascii")


def code_digest(code: str) -> bytes:
    return hashlib.sha256(code.encode("utf-8", "surrogatepass")).digest()


class IssuedInvitation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    code: str
    link: str
    created_at: datetime
    expires_at: datetime


class OutstandingInvitation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    issuer_account_id: str
    issuer_username: str
    issuer_display_name: str
    created_at: datetime
    expires_at: datetime


class InvitationList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invitations: list[OutstandingInvitation]


class Acceptance(inputs.RequestModel):
    code: str


class Accepted(BaseModel):
    model_config = ConfigDict(extra="forbid")
    server_id: str


@router.post("/servers/{server}/invitations", operation_id="issueInvitation", status_code=201,
             response_model=IssuedInvitation, responses=_REFUSALS)
def issue(server: str, current: SessionDep, request: Request, response: Response) -> IssuedInvitation:
    """Any current member (SRV-10; Q7a), within the issuance limit (Q7i)."""
    state = request.app.state
    with state.engine.connect() as connection:
        connection.execute(text("SELECT 1 FROM servers WHERE id = :s FOR SHARE"), {"s": server})
        member_of(connection, server, current, lock=True)
        try:
            state.rate_limits.invitation_issuance(current.account_id)
        except DomainError:
            _event("issue_refused", account=current.account_id, outcome="InvitationIssuanceLimitReached")
            raise
        code, invitation, now = new_code(), new_id(), state.clock.now()
        connection.execute(text(
            "INSERT INTO invitations (id, server_id, issuer_account_id, code_digest, created_at, expires_at)"
            " VALUES (:i, :s, :a, :d, :t, :e)"),
            {"i": invitation, "s": server, "a": current.account_id, "d": code_digest(code), "t": now,
             "e": now + LIFETIME})
        connection.commit()
    # The deployment's one approved origin (OPS-2); with several, the lexicographically smallest; with none, a link
    # relative to the page (delegated, DOC-2).
    origin = min(state.config.origins.approved) if state.config.origins.approved else ""
    response.headers["Cache-Control"] = "no-store"
    _event("issued", account=current.account_id, invitation=invitation)
    return IssuedInvitation(id=invitation, code=code, link=f"{origin}{LINK_PATH}#{code}", created_at=now,
                            expires_at=now + LIFETIME)


@router.get("/servers/{server}/invitations", operation_id="listInvitations", response_model=InvitationList,
            responses=_REFUSALS)
def list_outstanding(server: str, current: SessionDep, request: Request) -> InvitationList:
    """A server administrator sees the unaccepted, unrevoked, unexpired invitations, never a code or digest (SRV-14)."""
    state = request.app.state
    with state.engine.connect() as connection:
        held = member_of(connection, server, current)
        if not held.is_server_administrator:
            raise forbidden()
        rows = connection.execute(text(
            "SELECT i.id, i.issuer_account_id, a.username, a.display_name, i.created_at, i.expires_at"
            " FROM invitations i JOIN accounts a ON a.id = i.issuer_account_id WHERE i.server_id = :s"
            " AND i.accepted_at IS NULL AND i.revoked_at IS NULL AND i.expires_at > :now"
            " ORDER BY i.created_at, i.id COLLATE \"C\""), {"s": server, "now": state.clock.now()}).all()
    return InvitationList(invitations=[OutstandingInvitation(
        id=r.id, issuer_account_id=r.issuer_account_id, issuer_username=r.username,
        issuer_display_name=r.display_name or r.username, created_at=r.created_at, expires_at=r.expires_at)
        for r in rows])


@router.delete("/invitations/{invitation}", operation_id="revokeInvitation", status_code=204, responses=_REFUSALS)
def revoke(invitation: str, current: SessionDep, request: Request) -> Response:
    """The issuer or any server administrator (Q7e); another member gets ``Forbidden``, a non-member ``NotFound``
    (R6h). Revoking an invitation already revoked or accepted changes nothing (delegated, DOC-2)."""
    state = request.app.state
    with state.engine.connect() as connection:
        found = connection.execute(text(
            "SELECT i.server_id, i.issuer_account_id FROM invitations i JOIN servers s ON s.id = i.server_id"
            " WHERE i.id = :i AND s.instance = :n"), {"i": invitation, "n": current.instance}).one_or_none()
        if found is None:
            raise not_found()
        connection.rollback()
        connection.execute(text("SELECT 1 FROM servers WHERE id = :s FOR SHARE"), {"s": found.server_id})
        connection.execute(text("SELECT 1 FROM invitations WHERE id = :i FOR UPDATE"), {"i": invitation})
        held = member_of(connection, found.server_id, current, lock=True)
        if not held.is_server_administrator and found.issuer_account_id != current.account_id:
            connection.rollback()
            raise forbidden()
        connection.execute(text("UPDATE invitations SET revoked_at = :t WHERE id = :i AND accepted_at IS NULL"
                                " AND revoked_at IS NULL"), {"t": state.clock.now(), "i": invitation})
        connection.commit()
    return Response(status_code=204)


@router.post("/invitation-acceptances", operation_id="acceptInvitation", status_code=201, response_model=Accepted,
             responses=_REFUSALS)
def accept(body: Acceptance, current: SessionDep, request: Request) -> Accepted:
    state = request.app.state
    source = from_request(request)
    try:
        state.rate_limits.invitation_acceptance(source, current.account_id)  # every attempt counts
    except DomainError:
        _event("accept_refused", account=current.account_id, source=source, outcome="RateLimited")
        raise
    try:
        server, invitation = _accept(state, current, code_digest(body.code))
    except DomainError as exc:
        _event("accept_refused", account=current.account_id, source=source, outcome=exc.domain_error)
        raise
    _event("accepted", account=current.account_id, source=source, invitation=invitation)
    return Accepted(server_id=server)


def _accept(state, current: CurrentSession, digest: bytes) -> tuple[str, str]:  # noqa: ANN001
    with state.engine.connect() as connection:
        server = connection.execute(text(
            "SELECT i.server_id FROM invitations i JOIN servers s ON s.id = i.server_id"
            " WHERE i.code_digest = :d AND s.instance = :n"), {"d": digest, "n": current.instance}).scalar()
        if server is None:
            raise DomainError.named("InvitationNotFound")
        connection.rollback()
        connection.execute(text("SELECT 1 FROM servers WHERE id = :s FOR SHARE"), {"s": server})
        row = connection.execute(text(
            "SELECT id, accepted_at, revoked_at, expires_at FROM invitations WHERE code_digest = :d FOR UPDATE"),
            {"d": digest}).one_or_none()
        if row is None:  # the server was deleted meanwhile
            connection.rollback()
            raise DomainError.named("InvitationNotFound")
        now = state.clock.now()
        refusal = None
        if membership(connection, server, current.account_id) is not None:
            refusal = "AlreadyMember"  # Q7j; the code is not consumed
        elif row.revoked_at is not None:
            refusal = "InvitationRevoked"  # also an invitation SRV-14 invalidated at its issuer's departure
        elif row.accepted_at is not None:
            refusal = "InvitationAlreadyUsed"
        elif now >= row.expires_at:
            refusal = "InvitationExpired"
        if refusal:
            connection.rollback()
            raise DomainError.named(refusal)
        usable = connection.execute(text("SELECT state = 'active' AND NOT restore_locked FROM accounts WHERE id = :a"
                                         " FOR SHARE"), {"a": current.account_id}).scalar()
        if not usable:  # deleted, deactivated, or locked since the session was read
            connection.rollback()
            raise DomainError.named("SessionRequired")
        try:
            connection.execute(text("INSERT INTO memberships (server_id, account_id, position, joined_at)"
                                    " VALUES (:s, :a, 'member', :t)"), {"s": server, "a": current.account_id, "t": now})
        except sqlalchemy.exc.IntegrityError:
            connection.rollback()
            raise DomainError.named("AlreadyMember") from None
        connection.execute(text("UPDATE invitations SET accepted_by = :a, accepted_at = :t WHERE id = :i"),
                           {"a": current.account_id, "t": now, "i": row.id})
        from concord.events import control

        control(connection, server, "membership.joined", now, current.account_id, {"account": current.account_id},
                current.instance)
        connection.commit()
    return server, row.id
