"""Approved-origin parsing and comparison (WS-3 to WS-6; ADR 0020 A22a–c; `06` P20).

An entry is normalized (lowercase scheme and host, IDNA A-labels, default port dropped) and compared exactly. Only
``https`` is accepted, except ``http`` for a loopback host in development mode. Wildcards, paths, queries,
fragments, userinfo, and multiple origins in one entry are malformed.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

import idna

DEFAULT_PORTS = {"https": 443, "http": 80}
LOOPBACK_NAMES = {"localhost"}


class OriginError(ValueError):
    """An origin value is malformed or not permitted."""


def is_loopback_host(host: str) -> bool:
    host = host.lower()
    if host in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")
# WHATWG URL parsing treats a host whose last label is numeric (decimal or 0x-hex) as IPv4, so "0x7f000001" or
# "127.1" would reach a different host than the entry seems to name; only a canonical dotted quad is accepted.
_NUMERIC_LABEL = re.compile(r"^(0x[0-9a-f]*|[0-9]+)$")


def _canonical_host(host: str) -> str:
    """Lowercase A-label host or canonical IP literal, or raise OriginError (ADR 0020 A22b)."""
    if host.startswith("[") or ":" in host:
        try:
            return str(ipaddress.IPv6Address(host.strip("[]")))
        except ValueError as exc:
            raise OriginError("an origin host is not a valid IP address") from exc
    try:
        return str(ipaddress.IPv4Address(host))
    except ValueError:
        pass
    if host.endswith("."):
        raise OriginError("an origin host has no trailing dot")
    try:
        # UTS 46 non-transitional mapping, the form browsers serialize (IDNA 2008), never IDNA 2003.
        ascii_host = idna.encode(host, uts46=True, transitional=False).decode("ascii")
    except idna.IDNAError as exc:
        raise OriginError("an origin host is not a valid domain name") from exc
    labels = ascii_host.split(".")
    if not all(_LABEL.match(label) for label in labels):
        raise OriginError("an origin host is not a valid domain name")
    if _NUMERIC_LABEL.match(labels[-1]):
        raise OriginError("a numeric host must be a canonical dotted-quad IPv4 address")
    return ascii_host


def normalize_origin(value: str, *, allow_loopback_http: bool = False) -> str:
    """Return the canonical serialized origin, or raise OriginError."""
    if not isinstance(value, str) or not value or value.strip() != value:
        raise OriginError("an origin must be a non-empty string without surrounding whitespace")
    if "*" in value:
        raise OriginError("wildcard origins are not accepted (WS-6)")
    if value == "null" or "," in value or " " in value:
        raise OriginError("an entry names exactly one origin")
    if "%" in value or ";" in value or "\\" in value:
        raise OriginError("an origin host is not a valid domain name")
    parts = urlsplit(value)
    scheme = parts.scheme.lower()
    if scheme not in DEFAULT_PORTS:
        raise OriginError("an origin must use https")
    if "@" in parts.netloc:
        raise OriginError("an origin carries no userinfo")
    if parts.path or parts.query or parts.fragment or "?" in value or "#" in value:
        raise OriginError("an origin carries no path, query, or fragment")
    if not parts.hostname:
        raise OriginError("an origin names a host")
    try:
        port = parts.port
    except ValueError as exc:
        raise OriginError("an origin port must be a number from 1 to 65535") from exc
    if port is not None and not 1 <= port <= 65535:
        raise OriginError("an origin port must be a number from 1 to 65535")
    host = _canonical_host(parts.hostname)
    if scheme == "http" and not (allow_loopback_http and is_loopback_host(host)):
        raise OriginError("an origin must use https (http only for loopback in development mode)")
    shown_host = f"[{host}]" if ":" in host else host
    if port is None or port == DEFAULT_PORTS[scheme]:
        return f"{scheme}://{shown_host}"
    return f"{scheme}://{shown_host}:{port}"


@dataclass(frozen=True)
class OriginPolicy:
    """The approved set. An empty set approves nothing (WS-4)."""

    approved: frozenset[str]
    allow_loopback_http: bool = False

    def approves(self, presented: str | None) -> bool:
        """Whether a presented ``Origin`` header is approved (WS-5)."""
        if not self.approved or presented is None:
            return False
        try:
            return normalize_origin(presented, allow_loopback_http=self.allow_loopback_http) in self.approved
        except OriginError:
            return False
