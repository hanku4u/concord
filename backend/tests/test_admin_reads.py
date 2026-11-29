"""`10` stage 7's backend reads: resolving an account by exact username (UI-7; ADR 0027; `05` T64) and the audit
read (ADR 0020 A18d, A18e; S3a, S3c, S3d)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from concord.config import RateLimitsConfig
from concord.ratelimit import RateLimits
from test_messages import dm
from test_servers_channels import Actors, world  # noqa: F401

pytestmark = pytest.mark.db


def resolve(a: Actors, who: str, username: str):  # noqa: ANN201
    return a.do(who, "get", f"/accounts/by-username/{username}")


# UI-7
def test_ui7_resolves_one_exact_username_to_the_account_only(world) -> None:
    a, _ = world
    found = resolve(a, "alice", "BOB")  # Q2a's folding
    assert found.status_code == 200
    assert found.json() == {"id": a.id("bob"), "username": "bob", "display_name": "bob"}  # no content, no authority
    for partial in ("bo", "b", "bob%25", "bob*"):
        assert resolve(a, "alice", partial).json()["domain_error"] == "NotFound"  # no prefix or partial lookup
    a.sql("UPDATE accounts SET state = 'deleted' WHERE id = :a", a=a.id("dave"))
    assert resolve(a, "alice", "dave").json()["domain_error"] == "NotFound"


def test_t64_resolutions_count_against_the_conversation_start_limit(world) -> None:
    a, _ = world
    state = a.application.state
    state.rate_limits = RateLimits(RateLimitsConfig(conversation_start_per_account=3, sign_in_per_source=1000,
                                                    sign_in_per_username=1000), state.clock)
    assert resolve(a, "alice", "bob").status_code == 200
    assert dm(a, "alice", "bob").status_code in (200, 201)
    assert resolve(a, "alice", "carol").status_code == 200
    refused = resolve(a, "alice", "carol")  # the fourth in the hour, resolutions and starts together
    assert refused.status_code == 429 and refused.json()["category"] == "rate_limited"
    state.clock.advance(timedelta(hours=1))
    assert resolve(a, "alice", "carol").status_code == 200


# A18d, A18e
def test_the_audit_read_is_for_instance_administrators_newest_first_paged_and_unaudited(world) -> None:
    a, _ = world
    for name in ("bob", "carol", "dave"):  # three audited actions: ending each one's sessions
        assert a.do("opsadmin", "delete", f"/accounts/{a.id(name)}/sessions").status_code == 204
        a.application.state.clock.advance(timedelta(seconds=1))
    refused = a.do("alice", "get", "/admin/audit-records")
    assert refused.status_code == 403 and refused.json()["domain_error"] == "Forbidden"
    before = a.sql("SELECT count(*) FROM audit_records")[0][0]

    first = a.do("opsadmin", "get", "/admin/audit-records?limit=2").json()
    assert [r["target_id"] for r in first["records"]] == [a.id("dave"), a.id("carol")]  # newest first (S3c)
    assert set(first["records"][0]) == {"id", "occurred_at", "actor_kind", "actor_id", "action", "target_type",
                                        "target_id", "server_id", "outcome"}  # the A18e fields only
    rest = a.do("opsadmin", "get", f"/admin/audit-records?limit=2&cursor={first['next_cursor']}").json()
    # The next two in S3c's order (a tie on the instant broken by identifier), with no duplicate across the boundary.
    expected = [r[0] for r in a.sql('SELECT id FROM audit_records ORDER BY occurred_at DESC, id COLLATE "C" DESC')]
    assert [r["id"] for r in first["records"] + rest["records"]] == expected[:4]
    assert a.sql("SELECT count(*) FROM audit_records")[0][0] == before  # reading is not audited (A18d)

    bad = a.do("opsadmin", "get", "/admin/audit-records?cursor=not-a-cursor")
    assert bad.status_code == 422 and bad.json()["details"] == {"fields": [{"field": "cursor", "rule": "cursor"}]}
    assert "domain_error" not in bad.json()  # S3d: no domain identifier


def test_the_audit_read_breaks_ties_on_the_same_instant_by_identifier(world) -> None:
    a, _ = world
    for name in ("bob", "carol", "dave"):  # three records at one clock instant (S3c's tie-break)
        a.do("opsadmin", "delete", f"/accounts/{a.id(name)}/sessions")
    seen, cursor = [], None
    while True:
        page = a.do("opsadmin", "get", "/admin/audit-records?limit=1" + (f"&cursor={cursor}" if cursor else "")).json()
        seen += [r["id"] for r in page["records"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    expected = [r[0] for r in a.sql('SELECT id FROM audit_records ORDER BY occurred_at DESC, id COLLATE "C" DESC')]
    assert seen == expected and len(set(seen)) == len(seen)  # every record once, in order, across ties


def test_a_caller_without_the_authority_is_refused_before_the_cursor_is_judged(world) -> None:
    a, _ = world
    refused = a.do("alice", "get", "/admin/audit-records?cursor=not-a-cursor")
    assert refused.status_code == 403 and refused.json()["domain_error"] == "Forbidden"
