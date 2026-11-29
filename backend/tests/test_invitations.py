"""`01` stage 5 with `03` stage 4: invitations (T7, T8, T13, T15, T18, T40, T64, T65, T75, T76, T79, T82, T83, T88,
T89, T94). T64's browser-side clauses (the page's requests and `Referer`) are the frontend's. T76's fallback cases
(untrusted peer, missing, malformed, and all-trusted headers) are the shared `client_source` rules tested by
test_ratelimit.py T45; here the acceptance route is shown to use them."""

from __future__ import annotations

import hashlib
import logging
import threading
from datetime import timedelta

import pytest

from concord.clock import FixedClock
from concord.config import RateLimitsConfig
from concord.ratelimit import RateLimits
from test_memberships import members, server_with
from test_registration import START
from test_servers_channels import Actors, world  # noqa: F401

pytestmark = pytest.mark.db


def issue(a: Actors, who: str, server: str):  # noqa: ANN201
    return a.do(who, "post", f"/servers/{server}/invitations")


def code_of(a: Actors, who: str, server: str) -> str:
    response = issue(a, who, server)
    assert response.status_code == 201, response.json()
    return response.json()["code"]


def accept(a: Actors, who: str, code: str):  # noqa: ANN201
    return a.do(who, "post", "/invitation-acceptances", json={"code": code})


def limits(a: Actors, **kw: int) -> None:
    defaults = {"sign_in_per_source": 1000, "sign_in_per_username": 1000}
    a.application.state.rate_limits = RateLimits(RateLimitsConfig(**(defaults | kw)), a.application.state.clock)


# T7, T13, T79, T82
def test_t7_an_invitation_is_single_use(world) -> None:
    a, _ = world
    server = server_with(a)
    code = code_of(a, "alice", server)
    assert accept(a, "bob", code).status_code == 201 and "bob" in members(a, server)
    used = accept(a, "carol", code)
    assert used.status_code == 409 and used.json()["domain_error"] == "InvitationAlreadyUsed"
    assert "carol" not in members(a, server)


def test_t13_an_account_joins_several_servers(world) -> None:
    a, _ = world
    first, second = server_with(a), server_with(a)
    accept(a, "bob", code_of(a, "alice", first))
    accept(a, "bob", code_of(a, "alice", second))
    assert "bob" in members(a, first) and "bob" in members(a, second)


def test_t79_concurrent_acceptances_admit_one(world) -> None:
    """Both acceptances wait on the held invitation row, then the first to commit wins."""
    from sqlalchemy import text

    a, _ = world
    server = server_with(a)
    code = code_of(a, "alice", server)
    tokens = {n: a.do(n, "get", "/session").json()["csrf_token"] for n in ("bob", "carol")}
    results: dict = {}

    def go(who: str) -> None:
        results[who] = a.client.post("/api/v1/invitation-acceptances", json={"code": code}, headers={
            "Cookie": f"__Host-concord_session={a.cookies[who]}", "X-CSRF-Token": tokens[who]})

    holder = a.application.state.engine.connect()
    holder.execute(text("SELECT 1 FROM invitations WHERE server_id = :s FOR UPDATE"), {"s": server})
    threads = [threading.Thread(target=go, args=(w,)) for w in ("bob", "carol")]
    try:
        for t in threads:
            t.start()
        with a.application.state.engine.connect() as watch:
            for _ in range(2000):
                waiting = watch.execute(text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
                                             " AND datname = current_database()")).scalar_one()
                watch.rollback()
                if waiting >= 2:
                    break
                threading.Event().wait(0.005)
        assert waiting >= 2  # both are blocked on the invitation row
    finally:
        holder.rollback()
        holder.close()
        for t in threads:
            t.join()
    codes = sorted(r.status_code for r in results.values())
    assert codes == [201, 409]
    loser = next(r for r in results.values() if r.status_code == 409)
    assert loser.json()["domain_error"] == "InvitationAlreadyUsed"
    assert len(members(a, server) & {"bob", "carol"}) == 1


def test_t82_an_existing_members_acceptance_does_not_consume_the_code(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    code = code_of(a, "alice", server)
    refused = accept(a, "bob", code)
    assert refused.status_code == 409 and refused.json()["domain_error"] == "AlreadyMember"
    assert accept(a, "carol", code).status_code == 201


# T8, T15
def test_t8_t15_an_invitation_expires_at_exactly_24_hours(world) -> None:
    a, _ = world
    server = server_with(a)
    first, second, third = (code_of(a, "alice", server) for _ in range(3))
    clock: FixedClock = a.application.state.clock
    clock.advance(timedelta(hours=24) - timedelta(seconds=1))
    assert accept(a, "bob", first).status_code == 201
    clock.advance(timedelta(seconds=1))
    assert accept(a, "carol", second).json()["domain_error"] == "InvitationExpired"
    clock.advance(timedelta(seconds=1))
    assert accept(a, "carol", third).json()["domain_error"] == "InvitationExpired"
    assert "carol" not in members(a, server)


# T18
def test_t18_any_member_issues_and_the_link_carries_the_code_in_the_fragment(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    response = issue(a, "bob", server)
    assert response.status_code == 201 and response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["link"] == f"https://chat.example.test/join#{body['code']}" and "?" not in body["link"]
    assert issue(a, "dave", server).status_code == 404  # a non-member
    for _ in range(19):
        issue(a, "bob", server)
    limited = issue(a, "bob", server)  # the 21st within the hour at the default limit
    assert limited.status_code == 429 and limited.json()["domain_error"] == "InvitationIssuanceLimitReached"


# T75
def test_t75_only_the_digest_is_stored(world) -> None:
    a, _ = world
    server = server_with(a)
    code = code_of(a, "alice", server)
    stored = a.sql("SELECT * FROM invitations")[0]
    assert code not in str(stored) and hashlib.sha256(code.encode()).digest() in stored
    assert accept(a, "bob", code[:-1] + ("A" if code[-1] != "A" else "B")).json()["domain_error"] == \
        "InvitationNotFound"
    assert accept(a, "bob", code).status_code == 201


# T83, T89
def test_t83_revocation(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    first = issue(a, "bob", server).json()
    refused = a.do("carol", "delete", f"/invitations/{first['id']}")
    assert refused.status_code == 403 and refused.json()["domain_error"] == "Forbidden"
    assert a.do("bob", "delete", f"/invitations/{first['id']}").status_code == 204
    assert accept(a, "dave", first["code"]).json()["domain_error"] == "InvitationRevoked"
    second = issue(a, "bob", server).json()
    assert a.do("alice", "delete", f"/invitations/{second['id']}").status_code == 204  # an administrator
    assert accept(a, "dave", second["code"]).json()["domain_error"] == "InvitationRevoked"
    assert a.do("dave", "delete", f"/invitations/{second['id']}").status_code == 404  # a non-member


def test_t89_administrators_list_outstanding_invitations(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    outstanding = issue(a, "bob", server).json()
    accept(a, "carol", code_of(a, "bob", server))
    a.do("bob", "delete", f"/invitations/{issue(a, 'bob', server).json()['id']}")
    a.sql("UPDATE invitations SET created_at = created_at - interval '25 hours', expires_at = expires_at -"
          " interval '25 hours' WHERE id = :i", i=issue(a, "bob", server).json()["id"])
    listing = a.do("alice", "get", f"/servers/{server}/invitations")
    assert listing.status_code == 200
    invitations = listing.json()["invitations"]
    assert [i["id"] for i in invitations] == [outstanding["id"]]
    assert invitations[0]["issuer_username"] == "bob" and set(invitations[0]) == {
        "id", "issuer_account_id", "issuer_username", "issuer_display_name", "created_at", "expires_at"}
    assert outstanding["code"] not in listing.text
    assert a.do("alice", "delete", f"/invitations/{outstanding['id']}").status_code == 204
    assert accept(a, "dave", outstanding["code"]).json()["domain_error"] == "InvitationRevoked"
    assert a.do("bob", "get", f"/servers/{server}/invitations").status_code == 403
    a.add("outsideadmin", instance_admin=True)
    for outsider in ("dave", "outsideadmin"):
        assert a.do(outsider, "get", f"/servers/{server}/invitations").status_code == 404


# T40, T88
def test_t40_rejoining_needs_a_new_invitation_and_starts_at_member(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
    a.do("bob", "delete", f"/servers/{server}/membership")
    assert a.do("bob", "get", f"/servers/{server}").status_code == 404  # no operation admits a former member
    assert a.do("bob", "get", f"/servers/{server}/channels").status_code == 404
    assert accept(a, "bob", code_of(a, "alice", server)).status_code == 201
    position = a.sql("SELECT position FROM memberships WHERE server_id = :s AND account_id = :a",
                     s=server, a=a.id("bob"))[0][0]
    assert position == "member"


def test_t88_a_departing_issuers_invitations_die_with_the_membership(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol", "dave")
    from_bob, from_carol, from_dave = (code_of(a, n, server) for n in ("bob", "carol", "dave"))
    a.add("erin")
    a.add("frank")
    accepted = code_of(a, "dave", server)
    accept(a, "erin", accepted)
    a.do("bob", "delete", f"/servers/{server}/membership")
    a.do("alice", "delete", f"/servers/{server}/members/{a.id('carol')}")
    assert a.do("dave", "delete", "/account", json={"password": "a long and unusual passphrase"}).status_code == 204
    for code in (from_bob, from_carol, from_dave):
        refused = accept(a, "frank", code)
        assert refused.json()["domain_error"] == "InvitationRevoked", refused.json()
    assert "erin" in members(a, server) and "frank" not in members(a, server)
    assert accept(a, "frank", code_of(a, "alice", server)).status_code == 201


# T65, T76, T94
@pytest.mark.parametrize("budget", ["account", "source"])
def test_t94_unknown_and_malformed_codes_are_refused_and_counted(world, budget: str) -> None:
    a, _ = world
    server = server_with(a)
    code = code_of(a, "alice", server)
    if budget == "account":
        limits(a, invitation_acceptance_per_account=2, invitation_acceptance_per_source=1000)
        callers = ("bob", "bob", "bob")
    else:  # different accounts from one source share its budget
        limits(a, invitation_acceptance_per_account=1000, invitation_acceptance_per_source=2)
        callers = ("bob", "carol", "dave")
    for who, bad in zip(callers[:2], ("A" * 22, "not a code!"), strict=True):
        refused = accept(a, who, bad)
        assert refused.status_code == 404 and refused.json()["domain_error"] == "InvitationNotFound"
    limited = accept(a, callers[2], code)
    assert limited.status_code == 429 and limited.json()["domain_error"] == "RateLimited"
    assert not members(a, server) & {"bob", "carol", "dave"}
    limits(a)  # fresh budgets: the code was not consumed
    assert accept(a, "carol", code).status_code == 201


def test_t65_acceptance_has_its_own_domain(world) -> None:
    from fastapi.testclient import TestClient

    from concord.client_source import networks

    a, _ = world
    server = server_with(a)
    code = code_of(a, "alice", server)
    limits(a, invitation_acceptance_per_account=1, invitation_acceptance_per_source=1000,
           registration_per_source=1, sign_in_per_source=1000, sign_in_per_username=1000)
    accept(a, "bob", "A" * 22)
    spent = accept(a, "bob", code)
    assert spent.status_code == 429 and "bob" not in members(a, server)  # refused, and the code not consumed
    assert a.client.post("/api/v1/registrations", json={"username": "newcomer", "password": "a long passphrase ok"},
                         headers={"Origin": "https://chat.example.test"}).status_code == 201
    assert a.client.post("/api/v1/sessions", json={"username": "carol", "password": "a long and unusual passphrase"},
                         headers={"Origin": "https://chat.example.test"}).status_code == 201
    # Another account from a different source still accepts within its own budget.
    a.application.state.trusted_proxies = networks(["10.0.0.5"])
    proxied = TestClient(a.application, base_url="https://chat.example.test", client=("10.0.0.5", 5000))
    token = a.do("carol", "get", "/session").json()["csrf_token"]
    other = proxied.post("/api/v1/invitation-acceptances", json={"code": code}, headers={
        "Cookie": f"__Host-concord_session={a.cookies['carol']}", "X-CSRF-Token": token,
        "X-Forwarded-For": "198.51.100.9"})
    assert other.status_code == 201
    # The reverse: registration's budget is spent, yet acceptance proceeds within its own.
    assert a.client.post("/api/v1/registrations", json={"username": "another", "password": "a long passphrase ok"},
                         headers={"Origin": "https://chat.example.test"}).status_code == 429
    a.application.state.clock.advance(timedelta(minutes=15))  # the window slides past bob's earliest attempt
    assert accept(a, "bob", code_of(a, "alice", server)).status_code == 201


def test_t76_the_acceptance_source_comes_through_the_trusted_proxy(world) -> None:
    from concord.client_source import networks

    a, _ = world
    server = server_with(a)
    a.application.state.trusted_proxies = networks(["10.0.0.5"])
    limits(a, invitation_acceptance_per_source=1, invitation_acceptance_per_account=1000)
    from fastapi.testclient import TestClient

    proxied = TestClient(a.application, base_url="https://chat.example.test", client=("10.0.0.5", 5000))
    code_one, code_two = code_of(a, "alice", server), code_of(a, "alice", server)

    def via(who: str, code: str, forwarded: str):  # noqa: ANN202
        cookie = a.cookies[who]
        return proxied.post("/api/v1/invitation-acceptances", json={"code": code}, headers={
            "Cookie": f"__Host-concord_session={cookie}", "X-CSRF-Token": a.do(who, "get", "/session").json()[
                "csrf_token"], "X-Forwarded-For": forwarded})

    assert via("bob", code_one, "203.0.113.1").status_code == 201
    assert via("carol", code_two, "203.0.113.2").status_code == 201  # a separate source
    assert via("dave", code_of(a, "alice", server), "203.0.113.1").status_code == 429  # the same source again


# T64
def test_t64_the_code_appears_in_no_log_or_audit_record(world, caplog: pytest.LogCaptureFixture) -> None:
    a, _ = world
    server = server_with(a)
    with caplog.at_level(logging.DEBUG):
        code = code_of(a, "alice", server)
        accept(a, "bob", code)
        accept(a, "carol", code)  # refused
        expired = code_of(a, "alice", server)
        a.application.state.clock.advance(timedelta(hours=25))
        refused = accept(a, "carol", expired)
    for secret in (code, expired):
        assert secret not in caplog.text and secret not in refused.text
        assert secret not in str(a.sql("SELECT * FROM audit_records"))


def test_a_deactivation_during_acceptance_refuses_it(world, monkeypatch: pytest.MonkeyPatch) -> None:
    import concord.api.invitations as api

    a, _ = world
    server = server_with(a)
    code = code_of(a, "alice", server)
    real = api.membership

    def deactivate_then_check(connection, server_id, account_id, **kw):  # noqa: ANN001, ANN202
        a.sql("UPDATE accounts SET state = 'deactivated' WHERE id = :a", a=account_id)  # commits meanwhile
        return real(connection, server_id, account_id, **kw)

    monkeypatch.setattr(api, "membership", deactivate_then_check)
    refused = accept(a, "bob", code)
    assert refused.status_code == 401 and "bob" not in members(a, server)
    assert a.sql("SELECT accepted_at FROM invitations")[0][0] is None  # nothing consumed


def test_outcomes_are_logged_without_the_code(world, caplog: pytest.LogCaptureFixture) -> None:
    a, _ = world
    server = server_with(a)
    with caplog.at_level(logging.INFO, logger="concord.invitations"):
        code = code_of(a, "alice", server)
        accept(a, "bob", code)
        accept(a, "carol", code)
    assert "event=issued" in caplog.text and "event=accepted" in caplog.text
    assert "outcome=InvitationAlreadyUsed" in caplog.text and code not in caplog.text
