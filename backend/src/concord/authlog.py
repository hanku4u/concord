"""Authentication events, logged without secrets (`02` P35; ADR 0020 A11).

Each record carries the event, the account identifier when known, the client source as AUTH-14 establishes it, and
a cause where one applies; the time is the log record's. The event and cause are fixed vocabularies, the account is
an opaque identifier, and a source that does not parse as an IP address is logged as ``unparsed``, so no
submitted username or secret reaches the log (a user may have typed their password into the username field).
"""

from __future__ import annotations

import ipaddress
import logging
from enum import StrEnum

from concord.ids import is_id

log = logging.getLogger("concord.auth")


class AuthEvent(StrEnum):
    SIGN_IN_SUCCEEDED = "sign_in_succeeded"
    SIGN_IN_FAILED = "sign_in_failed"
    SIGN_IN_RATE_LIMITED = "sign_in_rate_limited"
    REGISTRATION_SUCCEEDED = "registration_succeeded"
    REGISTRATION_RATE_LIMITED = "registration_rate_limited"
    SIGN_OUT = "sign_out"
    SESSION_REVOKED = "session_revoked"
    BOOTSTRAP = "bootstrap"
    OPERATOR_RESET = "operator_reset"
    HANDSHAKE_REFUSED = "handshake_refused"
    SOURCE_FALLBACK = "source_fallback"
    SESSION_REFUSED = "session_refused"
    PASSWORD_CHANGED = "password_changed"
    PASSWORD_CHANGE_REFUSED = "password_change_refused"
    ACCOUNT_DELETION_REFUSED = "account_deletion_refused"


class AuthCause(StrEnum):
    FORWARDED_MISSING = "forwarded_missing"
    FORWARDED_MALFORMED = "forwarded_malformed"
    FORWARDED_ALL_TRUSTED = "forwarded_all_trusted"
    SESSION_MISSING = "session_missing"  # no cookie, or one that names no session (unknown or revoked)
    SESSION_EXPIRED = "session_expired"
    ACCOUNT_UNUSABLE = "account_unusable"
    ORIGIN_NOT_APPROVED = "origin_not_approved"
    PASSWORD_CHANGE_REQUIRED = "password_change_required"


def auth_event(event: AuthEvent, *, source: str, account_id: str | None = None,
               cause: AuthCause | None = None) -> None:
    if not isinstance(event, AuthEvent) or (cause is not None and not isinstance(cause, AuthCause)):
        raise ValueError("events and causes come from the fixed vocabulary")
    if account_id is not None and not is_id(account_id):
        raise ValueError("the authentication log takes an account identifier, never a submitted name")
    try:
        shown = str(ipaddress.ip_address(source))
    except ValueError:
        shown = "unparsed"  # never echo a source that is not an address
    log.info("auth event=%s account=%s source=%s%s", event.value, account_id or "-", shown,
             f" cause={cause.value}" if cause else "")
