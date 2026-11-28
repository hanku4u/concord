"""Opaque identifiers (P3; D8 and Q4a, delegated, chosen at `03` stage 1).

An identifier is 22 characters of base64url over 128 random bits: never sequential, never enumerable, never a bare
local integer (ID-1). The instance is implied by the deployment and recorded separately, so a later federation can
qualify an identifier without rewriting it.
"""

from __future__ import annotations

import base64
import re
import secrets

_ID = re.compile(r"^[A-Za-z0-9_-]{22}$")


def new_id() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(16)).rstrip(b"=").decode("ascii")


def is_id(value: object) -> bool:
    return isinstance(value, str) and bool(_ID.match(value))
