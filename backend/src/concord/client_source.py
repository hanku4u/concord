"""The client source behind trusted proxies (AUTH-14; ADR 0020 A8c; `02` P50).

``X-Forwarded-For`` is consulted only when the socket peer is a trusted proxy. Its lines are joined in order and read
right to left, skipping trusted addresses; the first well-formed, untrusted entry is the client source, and nothing to
its left is parsed. If an entry reached before that point is malformed, or the header is missing or all trusted, the
source falls back to the socket peer and the reason is returned so the caller logs it.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

Network = ipaddress.IPv4Network | ipaddress.IPv6Network
Address = ipaddress.IPv4Address | ipaddress.IPv6Address


@dataclass(frozen=True)
class ClientSource:
    address: str
    fallback: str | None = None  # why the socket peer was used although it is a trusted proxy


def networks(entries: Iterable[str]) -> tuple[Network, ...]:
    return tuple(ipaddress.ip_network(entry, strict=False) for entry in entries)


def _parse(value: str) -> Address | None:
    value = value.strip()
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped
    return address


def _trusted(address: Address, trusted: Sequence[Network]) -> bool:
    return any(address.version == net.version and address in net for net in trusted)


def client_source(peer: str, forwarded: Sequence[str], trusted: Sequence[Network]) -> ClientSource:
    peer_address = _parse(peer)
    if peer_address is None:
        return ClientSource(peer)
    if not _trusted(peer_address, trusted):
        return ClientSource(str(peer_address))  # an untrusted peer's header never chooses the source
    if not forwarded:
        return ClientSource(str(peer_address), "missing")
    entries = ",".join(forwarded).split(",")
    for raw in reversed(entries):
        address = _parse(raw)
        if address is None:
            return ClientSource(str(peer_address), "malformed")
        if not _trusted(address, trusted):
            return ClientSource(str(address))
    return ClientSource(str(peer_address), "all_trusted")


def from_request(request) -> str:  # noqa: ANN001 - a Starlette Request
    """The established source for a request, logging a fallback (`02` T45). Needs ``app.state.trusted_proxies``."""
    from concord.authlog import AuthCause, AuthEvent, auth_event

    # Uvicorn always reports a peer; only an in-process test transport may not, and then all such requests share
    # one source key.
    peer = request.client.host if request.client else ""
    result = client_source(peer, request.headers.getlist("x-forwarded-for"), request.app.state.trusted_proxies)
    if result.fallback is not None:
        auth_event(AuthEvent.SOURCE_FALLBACK, source=result.address, cause=AuthCause(f"forwarded_{result.fallback}"))
    return result.address
