"""The error envelope, categories, and status mapping (`05` P10; S2a and S2b chosen at `05` stage 1).

Envelope (S2a): ``{"category", "domain_error"?, "message", "details"?, "request_id"}``. ``domain_error`` appears only
for an identifier a spec names; an unnamed denial carries only its category (`05` "Confirmed and proposed domain
identifiers"). No envelope ever contains an input value, a secret, a stack trace, or a database error string.

Status mapping (S2b) is ``STATUS``. Every validation failure is 422, including malformed JSON.
"""

from __future__ import annotations

import logging
import secrets
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("concord.errors")

STATUS: dict[str, int] = {
    "unauthenticated": 401,
    "forbidden": 403,
    "not_found": 404,
    "conflict": 409,
    "validation_failed": 422,
    "rate_limited": 429,
    "internal": 500,
    "unavailable": 503,
}

# Confirmed domain identifiers and their categories (`05` "Confirmed and proposed domain identifiers"). An identifier
# not listed here is never sent.
DOMAIN_ERRORS: dict[str, str] = {
    "UsernameAlreadyTaken": "conflict",
    "UsernameInvalid": "validation_failed",
    "UsernameReserved": "validation_failed",
    "DisplayNameInvalid": "validation_failed",
    "ServerCreationForbidden": "forbidden",
    "ServerNameInvalid": "validation_failed",
    "ChannelNameInvalid": "validation_failed",
    "ChannelNameTaken": "conflict",
    "MessageTooLong": "validation_failed",
    "NotFound": "not_found",
    "Forbidden": "forbidden",
    "NotAMember": "forbidden",
    "MemberRemovalForbidden": "forbidden",
    "AlreadyMember": "conflict",
    "ServerRequiresAdministrator": "conflict",
    "LastChannelDeletionForbidden": "conflict",
    "EditWindowExpired": "conflict",
    "InvitationExpired": "conflict",
    "InvitationAlreadyUsed": "conflict",
    "InvitationRevoked": "conflict",
    "InvitationIssuanceLimitReached": "rate_limited",
    "InvitationNotFound": "not_found",
    "RecoveryNotRequired": "conflict",
    "RecoveryTargetUnusable": "conflict",
    "ServerNameConfirmationMismatch": "validation_failed",
    "InstanceAdministratorDeletionForbidden": "forbidden",
    "ConversationReadOnly": "forbidden",
    "DirectMessageNoticeNotAcknowledged": "forbidden",
    "AuditWriteFailed": "internal",
    "InvalidCredentials": "unauthenticated",
    "SessionRequired": "unauthenticated",
    "PasswordTooShort": "validation_failed",
    "PasswordTooLong": "validation_failed",
    "PasswordTooCommon": "validation_failed",
    "CurrentPasswordIncorrect": "forbidden",
    "PasswordChangeRequired": "forbidden",
    "OriginNotApproved": "forbidden",
    "SetupRequired": "conflict",
    "RateLimited": "rate_limited",
    "DeletionLedgerUnavailable": "unavailable",
    "PasswordHashingBusy": "unavailable",
    "RestoreInProgress": "unavailable",
    "RestoreRequired": "unavailable",
    "SchemaVersionMismatch": "unavailable",
    "CsrfTokenInvalid": "forbidden",
}

GENERIC_MESSAGES: dict[str, str] = {
    "unauthenticated": "Sign in to continue.",
    "forbidden": "You don't have permission to do that.",
    "not_found": "Not found.",
    "conflict": "That conflicts with the current state.",
    "validation_failed": "The request is not valid.",
    "rate_limited": "Too many attempts. Try again later.",
    "internal": "Something went wrong.",
    "unavailable": "The service is not ready to serve requests.",
}


class ErrorEnvelope(BaseModel):
    """The S2a error body every refusal carries (`05` P5), published in the schema for each operation's refusals."""

    model_config = ConfigDict(extra="forbid")

    category: str
    message: str
    request_id: str
    domain_error: str | None = None
    details: dict[str, Any] | None = None


def error_responses(*categories: str) -> dict[int | str, dict[str, Any]]:
    """The ``responses=`` entry for a route's refusal categories; always includes 422 so FastAPI's own validation
    body, which the backend never returns, is not published."""
    wanted = set(categories) | {"validation_failed"}
    return {STATUS[c]: {"model": ErrorEnvelope, "description": c} for c in STATUS if c in wanted}


class DomainError(Exception):
    """A refusal with a category and, where a spec names one, a domain identifier."""

    def __init__(self, category: str, domain_error: str | None = None, message: str | None = None,
                 details: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> None:
        if domain_error is not None and DOMAIN_ERRORS.get(domain_error) != category:
            raise ValueError(f"{domain_error} is not a confirmed {category} identifier")
        if category not in STATUS:
            raise ValueError(f"unknown category {category}")
        self.category = category
        self.domain_error = domain_error
        self.message = message or GENERIC_MESSAGES[category]
        self.details = details
        self.headers = headers
        super().__init__(domain_error or category)

    @classmethod
    def named(cls, domain_error: str, message: str | None = None, **kwargs: Any) -> DomainError:
        return cls(DOMAIN_ERRORS[domain_error], domain_error, message, **kwargs)


class OperatorRefusal(Exception):
    """An operator command's named refusal (`02` P49, `06` P52), reported on stderr with a non-zero exit, never as an
    HTTP response. ``code`` is the identifier from `05`'s table (for example ``SetupAlreadyCompleted``)."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def not_found() -> DomainError:
    """R6h: the caller cannot see the resource, whether or not it exists. Identical for both cases."""
    return DomainError.named("NotFound")


def forbidden() -> DomainError:
    """R6h: the caller can see the resource but lacks the permission."""
    return DomainError.named("Forbidden")


def new_request_id() -> str:
    return secrets.token_hex(8)


def request_id_of(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if rid is None:
        rid = request.state.request_id = new_request_id()
    return rid


def error_response(category: str, message: str | None = None, domain_error: str | None = None, *,
                   request_id: str | None = None, details: dict[str, Any] | None = None,
                   headers: dict[str, str] | None = None) -> JSONResponse:
    body: dict[str, Any] = {
        "category": category,
        "message": message or GENERIC_MESSAGES[category],
        "request_id": request_id or new_request_id(),
    }
    if domain_error is not None:
        body["domain_error"] = domain_error
    if details:
        body["details"] = details
    return JSONResponse(body, status_code=STATUS[category], headers=headers)


def _validation_details(exc: RequestValidationError) -> tuple[str | None, dict[str, Any]]:
    """Field locations and rule names only, never the input (`05` P7)."""
    fields: list[dict[str, str]] = []
    domain: str | None = None
    for error in exc.errors():
        loc = [str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path")]
        kind = str(error.get("type", "invalid"))
        if kind in DOMAIN_ERRORS and DOMAIN_ERRORS[kind] == "validation_failed" and domain is None:
            domain = kind
        # An unknown key is client-chosen text, so it is not echoed either.
        field = "(unknown field)" if kind == "extra_forbidden" else ".".join(loc) or "(body)"
        fields.append({"field": field, "rule": kind})
    return domain, {"fields": fields}


def install(app: FastAPI) -> None:
    """Register the envelope handlers and the request-id middleware on an app."""

    @app.middleware("http")
    async def assign_request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        rid = request_id_of(request)
        try:
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001
            # Handled here, not by an Exception handler: Starlette's ServerErrorMiddleware re-raises after
            # responding, and the server would then log the traceback and driver message. Type and request id only
            # (`05` T12).
            log.error("internal error %s on %s %s (request_id=%s)", type(exc).__name__, request.method,
                      request.url.path, rid)
            response = error_response("internal", None, None, request_id=rid)
        response.headers["X-Request-ID"] = rid
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError) -> JSONResponse:
        return error_response(exc.category, exc.message, exc.domain_error, request_id=request_id_of(request),
                              details=exc.details, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        domain, details = _validation_details(exc)
        return error_response("validation_failed", None, domain, request_id=request_id_of(request), details=details)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        category = {404: "not_found", 405: "not_found", 401: "unauthenticated", 403: "forbidden"}.get(
            exc.status_code, "validation_failed" if exc.status_code < 500 else "internal")
        return error_response(category, None, None, request_id=request_id_of(request))
