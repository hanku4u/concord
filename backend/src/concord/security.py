"""Request-security helpers: the derived CSRF token (ADR 0021 A1d; `05` P8) and the exact-`Origin` rule.

The token is ``HMAC-SHA256(CSRF secret, session identifier)``, base64url without padding. Nothing about it is
stored; validation recomputes it and compares in constant time. A new session row gets a new token, so the token
rotates at sign-in and at a password change, and rotating the secret invalidates every token. The header is
``X-CSRF-Token`` (A1c, delegated) and a refusal is ``CsrfTokenInvalid`` (A1e, delegated).

Registration and sign-in have no session yet, so they instead require an ``Origin`` that exactly matches an
approved origin, refused with ``OriginNotApproved`` (ADR 0020 A1d).
"""

from __future__ import annotations

import base64
import hashlib
import hmac

from fastapi import Request

from concord.errors import DomainError
from concord.origins import OriginPolicy

CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_SECRET_MIN_BYTES = 32


def csrf_token(secret: bytes, session_id: str) -> str:
    if len(secret) < CSRF_SECRET_MIN_BYTES:
        raise ValueError("the CSRF secret must be at least 32 bytes")
    digest = hmac.new(secret, session_id.encode("utf-8"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def check_csrf(request: Request, secret: bytes, session_id: str) -> None:
    """Refuse a state-changing request whose token is missing or wrong (AUTH-8)."""
    if request.method in SAFE_METHODS:
        return
    presented = request.headers.get(CSRF_HEADER)
    expected = csrf_token(secret, session_id).encode("ascii")
    # Headers decode as latin-1, so compare bytes: a non-ASCII header is a refusal, never a TypeError.
    if presented is None or not hmac.compare_digest(presented.encode("latin-1", "replace"), expected):
        raise DomainError.named("CsrfTokenInvalid")


def check_exact_origin(request: Request, policy: OriginPolicy) -> None:
    """Registration and sign-in: the request's ``Origin`` must exactly match an approved origin."""
    if not policy.approves(request.headers.get("origin")):
        raise DomainError.named("OriginNotApproved")
