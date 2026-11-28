"""`02` stage 2: rate limits, the proxy source, and secret-free authentication logs (T23, T24, T45, T62)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from concord.authlog import AuthEvent, auth_event
from concord.client_source import client_source, from_request, networks
from concord.clock import FixedClock
from concord.config import RateLimitsConfig
from concord.errors import DomainError
from concord.ids import new_id
from concord.ratelimit import MALFORMED_USERNAME_KEY, RateLimits, username_key

START = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
PROXY = networks(["10.0.0.1"])


def limits(clock: FixedClock, *, cap: int = 100_000, **overrides: int) -> RateLimits:
    return RateLimits(RateLimitsConfig(**overrides), clock, cap=cap)


def refused(fn, *args, name: str = "RateLimited") -> int:  # noqa: ANN001
    with pytest.raises(DomainError) as info:
        fn(*args)
    assert info.value.domain_error == name and info.value.category == "rate_limited"
    return int(info.value.headers["Retry-After"])


# T23 — the domains are separate and configured.
def test_t23_registration_exhaustion_leaves_sign_in_alone_and_the_reverse() -> None:
    clock = FixedClock(START)
    rl = limits(clock, registration_per_source=2, sign_in_per_source=2)
    rl.registration("203.0.113.1")
    rl.registration("203.0.113.1")
    refused(rl.registration, "203.0.113.1")
    rl.sign_in("203.0.113.1", "alice")  # sign-in still works from that source
    rl.sign_in("203.0.113.1", "alice")
    refused(rl.sign_in, "203.0.113.1", "bob")
    other = limits(clock, registration_per_source=2, sign_in_per_source=2)
    other.sign_in("203.0.113.2", "a1")
    other.sign_in("203.0.113.2", "a2")
    refused(other.sign_in, "203.0.113.2", "a3")
    other.registration("203.0.113.2")  # registration still works from that source


def test_t23_username_limit_applies_from_any_source_and_source_limit_to_any_username() -> None:
    rl = limits(FixedClock(START), sign_in_per_username=2, sign_in_per_source=100)
    rl.sign_in("203.0.113.1", "Alice")
    rl.sign_in("203.0.113.2", "alice")  # folded: the same counter
    refused(rl.sign_in, "198.51.100.7", "ALICE")
    rl.sign_in("198.51.100.7", "bob")


def test_t23_the_registration_window_is_an_hour_and_sign_in_fifteen_minutes() -> None:
    clock = FixedClock(START)
    rl = limits(clock, registration_per_source=1, sign_in_per_source=1)
    rl.registration("s")
    rl.sign_in("s", "u")
    assert refused(rl.registration, "s") == 3600 and refused(rl.sign_in, "s", "v") == 900
    clock.advance(timedelta(minutes=15))
    rl.sign_in("s", "v")
    refused(rl.registration, "s")
    clock.advance(timedelta(minutes=45))
    rl.registration("s")


def test_password_reentry_counts_against_the_username_only() -> None:
    rl = limits(FixedClock(START), sign_in_per_username=1, sign_in_per_source=1)
    rl.password_reentry("alice")
    refused(rl.sign_in, "203.0.113.1", "alice")
    rl.sign_in("203.0.113.1", "bob")  # the source counter was not consumed by the re-entry


def test_p36_the_other_domains_are_independent() -> None:
    rl = limits(FixedClock(START), invitation_acceptance_per_source=1, invitation_issuance_per_account=1,
                conversation_start_per_account=1, sign_in_per_source=1)
    account = new_id()
    rl.invitation_acceptance("s", account)
    rl.invitation_issuance(account)
    rl.conversation_start(account)
    rl.sign_in("s", "alice")
    for fn, args in ((rl.invitation_acceptance, ("s", new_id())), (rl.conversation_start, (account,)),
                     (rl.sign_in, ("s", "bob"))):
        refused(fn, *args)
    refused(rl.invitation_issuance, account, name="InvitationIssuanceLimitReached")  # `01` Q7i keeps its own name


# T62 — admitted attempts only, and bounded storage.
def test_t62_refused_attempts_are_not_counted_so_the_window_drains() -> None:
    clock = FixedClock(START)
    rl = limits(clock, sign_in_per_source=3, sign_in_per_username=100)
    for minute in range(3):  # three admitted attempts at 12:00, 12:01, 12:02
        rl.sign_in("s", f"user{minute}")
        clock.advance(timedelta(minutes=1))
    third = START + timedelta(minutes=2)
    for _ in range(5):  # five refused attempts, which must not extend the window
        refused(rl.sign_in, "s", "user9")
        clock.advance(timedelta(minutes=1))
    at(clock, third + timedelta(minutes=15) - timedelta(seconds=1))
    assert rl.sign_in_source.retry_after("s") is None  # the 12:00 and 12:01 attempts have drained
    at(clock, third + timedelta(minutes=15))
    for i in range(3):  # fully drained at the third admitted attempt + 15 minutes, not later
        rl.sign_in("s", f"later{i}")
    refused(rl.sign_in, "s", "later3")


def at(clock: FixedClock, moment: datetime) -> None:
    clock.advance(moment - clock.now())


def test_t62_the_table_is_capped_and_eviction_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    clock = FixedClock(START)
    rl = limits(clock, cap=10, sign_in_per_username=1, sign_in_per_source=100)
    with caplog.at_level(logging.WARNING, logger="concord.ratelimit"):
        for i in range(11):
            rl.sign_in("s", f"user{i:02d}")
            clock.advance(timedelta(seconds=1))
    # With a limit of 1, a key still held is refused: only the oldest, user00, was evicted.
    assert len(rl.sign_in_username) == 10 and rl.sign_in_username.retry_after("user00") is None
    assert all(rl.sign_in_username.retry_after(f"user{i:02d}") is not None for i in range(1, 11))
    assert "evicted the oldest" in caplog.text and "user00" not in caplog.text


def test_t62_malformed_usernames_share_one_key() -> None:
    rl = limits(FixedClock(START), sign_in_per_username=10_000, sign_in_per_source=10_000)
    for i in range(1000):
        rl.sign_in("s", f"bad name {i}!")
    assert len(rl.sign_in_username) == 1 and username_key("x") == MALFORMED_USERNAME_KEY


def test_drained_keys_are_pruned() -> None:
    clock = FixedClock(START)
    rl = limits(clock)
    for i in range(5):
        rl.sign_in(f"s{i}", f"user{i}")
    clock.advance(timedelta(minutes=16))
    rl.sign_in("fresh", "fresh")
    assert len(rl.sign_in_username) == 1 and len(rl.sign_in_source) == 1


# T45 — the source behind the trusted proxy (P50).
@pytest.mark.parametrize(("peer", "header", "expected", "fallback"), [
    ("10.0.0.1", ["203.0.113.5"], "203.0.113.5", None),
    ("10.0.0.1", ["198.51.100.6"], "198.51.100.6", None),
    ("203.0.113.50", ["198.51.100.6"], "203.0.113.50", None),  # an untrusted peer's header is ignored
    ("10.0.0.1", ["garbage, 203.0.113.9, 198.51.100.4"], "198.51.100.4", None),  # P50's prepended prefix
    ("10.0.0.1", ["garbage", "198.51.100.4"], "198.51.100.4", None),  # several lines, joined in order
    ("10.0.0.1", ["198.51.100.4, 10.0.0.1"], "198.51.100.4", None),  # trusted hops are skipped
    ("10.0.0.1", ["2001:db8::1"], "2001:db8::1", None),
    ("10.0.0.1", [], "10.0.0.1", "missing"),
    ("10.0.0.1", ["198.51.100.4, not-an-ip"], "10.0.0.1", "malformed"),
    ("10.0.0.1", ["10.0.0.1"], "10.0.0.1", "all_trusted"),
])
def test_t45_rightmost_untrusted_address_is_the_source(peer: str, header: list[str], expected: str,
                                                        fallback: str | None) -> None:
    result = client_source(peer, header, PROXY)
    assert (result.address, result.fallback) == (expected, fallback)


def test_t45_cidr_ranges_are_trusted() -> None:
    assert client_source("10.1.2.3", ["10.9.9.9, 203.0.113.5"], networks(["10.0.0.0/8"])).address == "203.0.113.5"


def _app() -> FastAPI:
    app = FastAPI()
    app.state.trusted_proxies = PROXY

    @app.get("/source")
    def source(request: Request) -> dict[str, str]:
        return {"source": from_request(request)}

    return app


def test_t45_two_clients_behind_the_proxy_count_separately_and_a_changed_header_still_hits_the_limit() -> None:
    rl = limits(FixedClock(START), sign_in_per_source=1, sign_in_per_username=100)
    client = TestClient(_app(), client=("10.0.0.1", 50000))
    a = client.get("/source", headers={"X-Forwarded-For": "203.0.113.1"}).json()["source"]
    b = client.get("/source", headers={"X-Forwarded-For": "203.0.113.2"}).json()["source"]
    rl.sign_in(a, "u1")
    rl.sign_in(b, "u2")  # a separate counter
    direct = TestClient(_app(), client=("198.51.100.9", 50000))
    first = direct.get("/source", headers={"X-Forwarded-For": "203.0.113.77"}).json()["source"]
    rl.sign_in(first, "u3")
    changed = direct.get("/source", headers={"X-Forwarded-For": "203.0.113.78"}).json()["source"]
    refused(rl.sign_in, changed, "u4")  # the untrusted client's header does not choose a fresh source


@pytest.mark.parametrize(("headers", "cause"), [({}, "forwarded_missing"),
                                               ({"X-Forwarded-For": "nope"}, "forwarded_malformed"),
                                               ({"X-Forwarded-For": "10.0.0.1"}, "forwarded_all_trusted")])
def test_t45_a_fallback_is_logged(caplog: pytest.LogCaptureFixture, headers: dict[str, str], cause: str) -> None:
    client = TestClient(_app(), client=("10.0.0.1", 50000))
    with caplog.at_level(logging.INFO, logger="concord.auth"):
        assert client.get("/source", headers=headers).json()["source"] == "10.0.0.1"
    assert "event=source_fallback" in caplog.text and f"cause={cause}" in caplog.text
    assert "nope" not in caplog.text


def test_an_untrusted_mapped_peer_is_read_as_ipv4() -> None:
    assert client_source("::ffff:203.0.113.5", [], PROXY).address == "203.0.113.5"
    assert client_source("::ffff:10.0.0.1", [], PROXY).address == "10.0.0.1"  # a trusted peer's fallback too


# T24 — authentication logs carry no secrets.
def test_t24_events_carry_event_account_and_source(caplog: pytest.LogCaptureFixture) -> None:
    account = new_id()
    with caplog.at_level(logging.INFO, logger="concord.auth"):
        auth_event(AuthEvent.SIGN_IN_SUCCEEDED, source="203.0.113.5", account_id=account)
        auth_event(AuthEvent.SIGN_IN_FAILED, source="203.0.113.5")  # unknown username: none logged
    assert f"event=sign_in_succeeded account={account} source=203.0.113.5" in caplog.text
    assert "event=sign_in_failed account=- source=203.0.113.5" in caplog.text
    # The time is the log record's own timestamp, written by the deployment's formatter (`06` P34).


@pytest.mark.parametrize("bad", [{"account_id": "alice"}, {"account_id": "correct horse battery staple"},
                                 {"cause": "hunter2"}, {"cause": "alice"}])
def test_t24_a_submitted_name_or_secret_cannot_be_logged(bad: dict[str, str]) -> None:
    with pytest.raises(ValueError):
        auth_event(AuthEvent.SIGN_IN_FAILED, source="203.0.113.5", **bad)


def test_t24_a_source_that_is_not_an_address_is_not_echoed(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="concord.auth"):
        auth_event(AuthEvent.SIGN_IN_FAILED, source="hunter2")
    assert "source=unparsed" in caplog.text and "hunter2" not in caplog.text


def test_concurrent_admits_never_exceed_the_limit() -> None:
    import threading

    rl = limits(FixedClock(START), sign_in_per_source=50, sign_in_per_username=10_000)
    admitted: list[int] = []

    def hammer() -> None:
        for i in range(100):
            try:
                rl.sign_in("s", f"u{i}")
                admitted.append(1)
            except DomainError:
                pass

    threads = [threading.Thread(target=hammer) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(admitted) == 50
