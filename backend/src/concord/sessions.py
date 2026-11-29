"""Session issuance (AUTH-2 to AUTH-7; ADR 0020 A1b, A6a, A20a, A20b; `02` P10, P11, P17).

The credential is 32 bytes from the OS CSPRNG, base64url without padding (256 bits; A20a delegated, DOC-2). Only its
SHA-256 digest is stored. A session carries its instance and account; the absolute deadline is fixed at creation and
the cookie expires with it (A1b). Issuing an 11th session for an account revokes the oldest (A6a), serialized on the
account row so concurrent issues cannot exceed the cap.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

from sqlalchemy import Connection, text

from concord.clock import Clock
from concord.ids import new_id

COOKIE_NAME = "__Host-concord_session"  # A1a's suffix (delegated, DOC-2) after AUTH-7's prefix
ABSOLUTE_LIFETIME = timedelta(days=30)  # AUTH-6
IDLE_TIMEOUT = timedelta(days=7)  # AUTH-6
SESSION_CAP = 10  # A6a


@dataclass(frozen=True)
class IssuedSession:
    session_id: str
    credential: str
    absolute_deadline: datetime
    revoked_for_cap: tuple[str, ...]


_BROWSERS = (("Edg/", "Edge"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari"))
_SYSTEMS = (("Windows", "Windows"), ("iPhone", "iOS"), ("iPad", "iOS"), ("Android", "Android"),
            ("Mac OS X", "macOS"), ("Linux", "Linux"))


def describe_client(user_agent: str | None) -> str:
    """A coarse description for the session list (P44): a browser family and a system, never the raw header."""
    ua = user_agent or ""
    browser = next((name for marker, name in _BROWSERS if marker in ua), "Unknown browser")
    system = next((name for marker, name in _SYSTEMS if marker in ua), None)
    return f"{browser} on {system}" if system else browser


def new_credential() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")


def digest(credential: str) -> bytes:
    return hashlib.sha256(credential.encode("ascii")).digest()


def issue(connection: Connection, account_id: str, instance: str, clock: Clock, *,
          now: datetime | None = None, client: str | None = None,
          password_change_required: bool = False) -> IssuedSession:
    """Create a session row in the caller's transaction; the caller commits. A revoked session's row is deleted
    (A21a, delegated, DOC-2), so revocation needs no state beyond the row's absence."""
    # Lock the account row: concurrent issues for one account queue here, so the cap holds (A6a).
    connection.execute(text("SELECT id FROM accounts WHERE id = :a FOR UPDATE"), {"a": account_id})
    now = now or clock.now()
    # Expired sessions do not count toward the cap; they are removed first (A14).
    connection.execute(text("DELETE FROM sessions WHERE account_id = :a AND (absolute_deadline <= :now"
                            " OR last_used_at + :idle <= :now)"), {"a": account_id, "now": now, "idle": IDLE_TIMEOUT})
    held = connection.execute(text(
        # Ties go to the lower identifier by byte order (P11), whatever the database's locale collation.
        'SELECT id FROM sessions WHERE account_id = :a AND instance = :i ORDER BY created_at, id COLLATE "C"'),
        {"a": account_id, "i": instance}).scalars().all()
    revoked = tuple(held[: max(0, len(held) - (SESSION_CAP - 1))])
    if revoked:
        connection.execute(text("DELETE FROM sessions WHERE id = ANY(:ids)"), {"ids": list(revoked)})
    credential = new_credential()
    session_id = new_id()
    deadline = now + ABSOLUTE_LIFETIME
    connection.execute(text(
        "INSERT INTO sessions (id, instance, account_id, credential_digest, created_at, absolute_deadline,"
        " last_used_at, client, password_change_required)"
        " VALUES (:id, :i, :a, :d, :now, :deadline, :now, :client, :restricted)"),
        {"id": session_id, "i": instance, "a": account_id, "d": digest(credential), "now": now,
         "deadline": deadline, "client": client, "restricted": password_change_required})
    return IssuedSession(session_id, credential, deadline, revoked)


def replace(connection: Connection, session_id: str, now: datetime) -> IssuedSession | None:
    """Replace a session's row with a new identifier and credential that keep its creation time and absolute
    deadline (P48), so the CSRF token rotates and AUTH-6 is not extended; the idle window resets (A15c)."""
    old = connection.execute(text("DELETE FROM sessions WHERE id = :id RETURNING instance, account_id, created_at,"
                                  " absolute_deadline, client"), {"id": session_id}).one_or_none()
    if old is None:  # ended meanwhile; the caller refuses
        return None
    credential, new = new_credential(), new_id()
    connection.execute(text(
        "INSERT INTO sessions (id, instance, account_id, credential_digest, created_at, absolute_deadline,"
        " last_used_at, client, password_change_required)"
        " VALUES (:id, :i, :a, :d, :created, :deadline, :now, :client, false)"),  # the change ends any restriction
        {"id": new, "i": old.instance, "a": old.account_id, "d": digest(credential), "created": old.created_at,
         "deadline": old.absolute_deadline, "now": now, "client": old.client})
    return IssuedSession(new, credential, old.absolute_deadline, ())


def sweep_expired(connection: Connection, now: datetime) -> int:
    """Delete every session past either lifetime limit (A14). Run at startup; presentation and issuance also
    remove expired rows they meet."""
    return connection.execute(text("DELETE FROM sessions WHERE absolute_deadline <= :now OR last_used_at + :idle"
                                   " <= :now"), {"now": now, "idle": IDLE_TIMEOUT}).rowcount


def end_presented(connection: Connection, cookie: str | None, instance: str) -> str | None:
    """End the session a request's cookie names, if any, in the caller's transaction (P47's replacement; P13).
    Returns the ended session's identifier. Live-connection closure joins at stage 6 (WS-8)."""
    if not cookie or not cookie.isascii():
        return None
    return connection.execute(text("DELETE FROM sessions WHERE credential_digest = :d AND instance = :i RETURNING id"),
                              {"d": digest(cookie), "i": instance}).scalar_one_or_none()


def clearing_cookie_header() -> str:
    """Sign-out's cookie: the AUTH-7 name and attributes with an expiry in the past (P14)."""
    return (f"{COOKIE_NAME}=; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; Path=/; Secure; HttpOnly;"
            " SameSite=Lax")


def cookie_header(issued: IssuedSession, now: datetime) -> str:
    """The AUTH-7 cookie: Secure, HttpOnly, host-only, SameSite=Lax, Path=/, expiring at the absolute deadline."""
    max_age = int((issued.absolute_deadline - now).total_seconds())
    # A deadline read back from PostgreSQL carries the connection's time zone; the cookie date is GMT.
    expires = format_datetime(issued.absolute_deadline.astimezone(UTC), usegmt=True)
    return (f"{COOKIE_NAME}={issued.credential}; Expires={expires};"
            f" Max-Age={max_age}; Path=/; Secure; HttpOnly; SameSite=Lax")
