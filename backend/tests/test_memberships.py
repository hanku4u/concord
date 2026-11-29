"""`01` stage 4 with `03` stage 2: memberships, appointment, demotion, removal, leaving, ADM-9, recovery, account
deletion and deactivation, and multiple instance administrators (T14, T19, T30 to T37, T40, T62, T63, T69, T80,
T86, T91, T93, T98). T13 and T40's rejoin need invitations (stage 5); T38, T39, and T41 need messages (`04`)."""

from __future__ import annotations

import threading

import pytest
import sqlalchemy.exc
from click.testing import CliRunner

from concord.cli import main
from concord.clock import FixedClock
from concord.errors import OperatorRefusal
from concord.ledger.storage import FileLedgerStorage
from concord.ledger.writer import LedgerWriter
from concord.operator import set_instance_administrator
from test_registration import PASSWORD, START
from test_servers_channels import Actors, ledger, new_server, world  # noqa: F401

pytestmark = pytest.mark.db


def admins(a: Actors, server: str) -> set[str]:
    rows = a.sql("SELECT a.username FROM memberships m JOIN accounts a ON a.id = m.account_id WHERE m.server_id = :s"
                 " AND m.position = 'administrator'", s=server)
    return {r[0] for r in rows}


def members(a: Actors, server: str) -> set[str]:
    rows = a.sql("SELECT a.username FROM memberships m JOIN accounts a ON a.id = m.account_id WHERE m.server_id = :s",
                 s=server)
    return {r[0] for r in rows}


def denied(a: Actors, action: str) -> int:
    return a.sql("SELECT count(*) FROM audit_records WHERE action = :x AND outcome = 'denied'", x=action)[0][0]


def succeeded(a: Actors, action: str) -> int:
    return a.sql("SELECT count(*) FROM audit_records WHERE action = :x AND outcome = 'succeeded'", x=action)[0][0]


def grant(a: Actors, config, username: str, *, revoke: bool = False):  # noqa: ANN001, ANN201
    path = config.settings.ledger.path
    return set_instance_administrator(a.application.state.engine, LedgerWriter(FileLedgerStorage(path), path,
                                      FixedClock(START)), FixedClock(START), username, grant=not revoke)


def server_with(a: Actors, *people: str) -> str:
    """A server created by alice (made an instance administrator for it, then revoked): alice is its only member
    administrator, and each of ``people`` is a member."""
    a.sql("UPDATE accounts SET instance_administrator = true WHERE username = 'alice'")
    server = new_server(a, owner="alice")
    a.sql("UPDATE accounts SET instance_administrator = false WHERE username = 'alice'")
    for name in people:
        a.join(server, name)
    return server


# T14
def test_t14_a_second_membership_is_refused_and_one_remains(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    with pytest.raises(sqlalchemy.exc.IntegrityError):
        a.join(server, "bob")
    assert a.sql("SELECT count(*) FROM memberships WHERE server_id = :s AND account_id = :a",
                 s=server, a=a.id("bob"))[0][0] == 1


# T30, T34, T80
def test_t30_appointment_is_immediate_audited_and_idempotent(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    assert a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")}).status_code == 204
    assert admins(a, server) == {"alice", "bob"} and succeeded(a, "role_appoint") == 1
    assert a.do("bob", "patch", f"/servers/{server}", json={"name": "Bob's"}).status_code == 200  # ADM-4 at once
    again = a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
    assert again.status_code == 204 and succeeded(a, "role_appoint") == 1  # a no-op writes nothing
    outsider = a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("dave")})
    assert outsider.json()["domain_error"] == "NotAMember"
    refused = a.do("carol", "post", f"/servers/{server}/administrators", json={"account": a.id("carol")})
    assert refused.status_code == 403 and refused.json()["domain_error"] == "Forbidden"
    assert denied(a, "role_appoint") == 2


def test_t34_replacing_the_sole_administrator_permits_departure(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
    assert a.do("alice", "delete", f"/servers/{server}/membership").status_code == 204
    assert admins(a, server) == {"bob"} and "alice" not in members(a, server)


def test_t80_demotion_and_its_limits(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
    assert a.do("alice", "delete", f"/servers/{server}/administrators/{a.id('bob')}").status_code == 204
    assert admins(a, server) == {"alice"} and "bob" in members(a, server) and succeeded(a, "role_demote") == 1
    sole = a.do("alice", "delete", f"/servers/{server}/administrators/{a.id('alice')}")
    assert sole.status_code == 409 and sole.json()["domain_error"] == "ServerRequiresAdministrator"
    assert admins(a, server) == {"alice"}
    a.sql("UPDATE accounts SET instance_administrator = true WHERE username = 'bob'")  # a member instance admin
    assert a.do("alice", "delete", f"/servers/{server}/administrators/{a.id('bob')}").status_code == 204
    assert succeeded(a, "role_demote") == 1  # demoting a Member changes nothing
    assert a.do("bob", "patch", f"/servers/{server}", json={"name": "Still mine"}).status_code == 200


# T31 to T33, T35 to T37, T63
def test_t31_t33_the_last_member_administrator_cannot_leave_or_be_demoted(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    leave = a.do("alice", "delete", f"/servers/{server}/membership")
    assert leave.status_code == 409 and leave.json()["domain_error"] == "ServerRequiresAdministrator"
    assert admins(a, server) == {"alice"}
    a.add("opsadmin3", instance_admin=True)  # a non-member instance administrator never counts
    assert a.do("alice", "delete", f"/servers/{server}/membership").status_code == 409


def test_t32_removal_rules_and_concurrent_removal(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    for actor, target in (("alice", "alice"), ("bob", "alice")):
        response = a.do(actor, "delete", f"/servers/{server}/members/{a.id(target)}")
        assert response.status_code == 403 and response.json()["domain_error"] == "MemberRemovalForbidden"
    assert admins(a, server) == {"alice"} and denied(a, "member_remove") == 2
    a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
    tokens = {n: a.do(n, "get", "/session").json()["csrf_token"] for n in ("alice", "bob")}
    barrier, results = threading.Barrier(2), []

    def remove(actor: str, target: str) -> None:
        barrier.wait(5)
        results.append(a.client.delete(f"/api/v1/servers/{server}/members/{a.id(target)}", headers={
            "Cookie": f"__Host-concord_session={a.cookies[actor]}", "X-CSRF-Token": tokens[actor]}).status_code)

    threads = [threading.Thread(target=remove, args=p) for p in (("alice", "bob"), ("bob", "alice"))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    # The second runs after the first commits and finds its caller no longer a member.
    assert sorted(results) == [204, 404] and len(admins(a, server)) == 1


def test_t35_t36_t37_removal_by_administrators_only(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    refused = a.do("bob", "delete", f"/servers/{server}/members/{a.id('carol')}")
    assert refused.json()["domain_error"] == "MemberRemovalForbidden" and "carol" in members(a, server)
    assert a.do("alice", "delete", f"/servers/{server}/members/{a.id('carol')}").status_code == 204
    assert "carol" not in members(a, server) and succeeded(a, "member_remove") == 1
    a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
    assert a.do("bob", "delete", f"/servers/{server}/members/{a.id('alice')}").status_code == 204  # T37
    assert members(a, server) == {"bob"}
    outsider = a.do("bob", "delete", f"/servers/{server}/members/{a.id('dave')}")
    assert outsider.json()["domain_error"] == "NotAMember"


def test_t40_a_former_member_reads_nothing(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    a.do("bob", "delete", f"/servers/{server}/membership")
    assert a.do("bob", "get", f"/servers/{server}").status_code == 404


def test_departure_clears_grants_and_invalidates_the_members_invitations(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    secret = a.do("alice", "post", f"/servers/{server}/channels", json={"name": "s", "private": True}).json()["id"]
    a.do("alice", "post", f"/channels/{secret}/access/{a.id('bob')}")
    a.sql("INSERT INTO invitations (id, server_id, issuer_account_id, code_digest, created_at, expires_at)"
          " VALUES ('AAAAAAAAAAAAAAAAAAAAAA', :s, :b, :d, now(), now() + interval '24 hours')",
          s=server, b=a.id("bob"), d=b"z" * 32)
    a.do("bob", "delete", f"/servers/{server}/membership")
    assert a.sql("SELECT count(*) FROM channel_grants")[0][0] == 0
    assert a.sql("SELECT revoked_at IS NOT NULL FROM invitations")[0][0] is True


def test_t63_a_deactivated_or_locked_administrator_still_counts_for_adm9(world) -> None:
    """ADM-9 counts every member administrator, deactivated or restore-locked included (ADM-15)."""
    a, config = world
    for change in ("state = 'deactivated'", "restore_locked = true"):
        server = server_with(a, "bob")
        a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
        a.sql(f"UPDATE accounts SET {change} WHERE username = 'alice'")
        # bob may leave: alice, though unusable, still counts, so the server keeps a member administrator.
        assert a.do("bob", "delete", f"/servers/{server}/membership").status_code == 204
        assert admins(a, server) == {"alice"}
        a.sql("UPDATE accounts SET state = 'active', restore_locked = false WHERE username = 'alice'")
    # A deactivated sole member instance administrator: the operator's revoke is still refused (operators get no
    # exception).
    a.add("ivy")
    grant(a, config, "ivy")
    server = new_server(a, owner="ivy")
    a.join(server, "carol")
    a.sql("UPDATE memberships SET position = 'member' WHERE account_id = :a", a=a.id("ivy"))
    a.sql("UPDATE accounts SET state = 'deactivated' WHERE username = 'ivy'")
    with pytest.raises(OperatorRefusal) as info:
        grant(a, config, "ivy", revoke=True)
    assert info.value.code == "ServerRequiresAdministrator"


# T19
def test_t19_revoke_refused_for_a_sole_member_instance_administrator(world) -> None:
    a, config = world
    a.add("bobadmin")
    grant(a, config, "bobadmin")
    server = new_server(a, owner="bobadmin")
    a.join(server, "carol")
    a.sql("UPDATE memberships SET position = 'member' WHERE account_id = :a", a=a.id("bobadmin"))
    before = len(ledger(config))
    with pytest.raises(OperatorRefusal) as info:
        grant(a, config, "bobadmin", revoke=True)
    assert info.value.code == "ServerRequiresAdministrator" and len(ledger(config)) == before
    assert a.sql("SELECT instance_administrator FROM accounts WHERE username = 'bobadmin'")[0][0]
    a.do("bobadmin", "post", f"/servers/{server}/administrators", json={"account": a.id("carol")})
    assert grant(a, config, "bobadmin", revoke=True).changed
    refused = a.do("bobadmin", "post", "/servers", json={"name": "New", "first_channel": "general"})
    assert refused.json()["domain_error"] == "ServerCreationForbidden"
    assert a.do("bobadmin", "get", "/session").status_code == 200  # sessions stay valid


# T62, T69, T93, T98
def orphan(a: Actors, *people: str, admin_state: str | None = None) -> str:
    """A server whose only member administrator is ``alice``, optionally made unusable; or none when ``None``."""
    server = server_with(a, *people)
    if admin_state == "none":
        a.sql("UPDATE memberships SET position = 'member' WHERE server_id = :s", s=server)
    elif admin_state:
        a.sql(f"UPDATE accounts SET {admin_state} WHERE username = 'alice'")
    return server


def test_t62_t69_recovery_by_a_non_member_instance_administrator(world) -> None:
    a, _ = world
    server = orphan(a, "bob", admin_state="none")
    listed = a.do("opsadmin", "get", "/admin/servers-needing-recovery").json()["servers"]
    assert [s["id"] for s in listed] == [server]
    roster = a.do("opsadmin", "get", f"/servers/{server}/recovery/members").json()["members"]
    assert {m["username"] for m in roster} == {"alice", "bob"} and set(roster[0]) == {"account_id", "username",
                                                                                     "display_name"}
    assert a.do("opsadmin", "post", f"/servers/{server}/recovery", json={"account": a.id("bob")}).status_code == 204
    assert admins(a, server) == {"bob"} and "opsadmin" not in members(a, server)
    assert a.do("bob", "patch", f"/servers/{server}", json={"name": "Recovered"}).status_code == 200  # ADM-4
    assert a.do("opsadmin", "get", f"/servers/{server}").status_code == 404  # no content access
    record = a.sql("SELECT actor_id, target_id, server_id, outcome FROM audit_records WHERE action = 'server_recovery'")
    assert [tuple(r) for r in record] == [(a.id("opsadmin"), server, server, "succeeded")]
    assert a.do("bob", "get", "/admin/servers-needing-recovery").status_code == 403


def test_t62_self_join_on_an_empty_server(world) -> None:
    a, _ = world
    server = server_with(a)
    a.sql("DELETE FROM memberships WHERE server_id = :s", s=server)
    assert a.do("opsadmin", "post", f"/servers/{server}/recovery",
                json={"account": a.id("opsadmin")}).status_code == 204
    assert admins(a, server) == {"opsadmin"}


def test_t93_recovery_counts_only_usable_administrators(world) -> None:
    a, _ = world
    for state in ("state = 'deactivated'", "restore_locked = true"):
        server = orphan(a, "bob", admin_state=state)
        assert a.do("opsadmin", "post", f"/servers/{server}/recovery",
                    json={"account": a.id("bob")}).status_code == 204
        a.sql("UPDATE accounts SET state = 'active', restore_locked = false WHERE username = 'alice'")
    healthy = server_with(a, "carol")
    refused = a.do("opsadmin", "post", f"/servers/{healthy}/recovery", json={"account": a.id("carol")})
    assert refused.json()["domain_error"] == "RecoveryNotRequired" and admins(a, healthy) == {"alice"}
    assert a.do("opsadmin", "get", f"/servers/{healthy}/recovery/members").json()["domain_error"] == \
        "RecoveryNotRequired"
    assert denied(a, "server_recovery") == 1


def test_t93_a_reactivation_before_commit_is_honoured(world, monkeypatch: pytest.MonkeyPatch) -> None:
    import concord.api.memberships as api

    a, _ = world
    server = orphan(a, "bob", admin_state="state = 'deactivated'")
    real = api.lock_server

    def reactivate_then_lock(connection, server_id):  # noqa: ANN001, ANN202
        a.sql("UPDATE accounts SET state = 'active' WHERE username = 'alice'")  # commits before the lock is taken
        return real(connection, server_id)

    first = a.do("opsadmin", "get", f"/servers/{server}/recovery/members")  # the first read of the precondition
    assert first.status_code == 200
    monkeypatch.setattr(api, "lock_server", reactivate_then_lock)
    response = a.do("opsadmin", "post", f"/servers/{server}/recovery", json={"account": a.id("bob")})
    assert response.json()["domain_error"] == "RecoveryNotRequired" and admins(a, server) == {"alice"}


def test_t98_unusable_targets_and_self_join(world) -> None:
    a, _ = world
    server = orphan(a, "bob", "carol", admin_state="none")
    a.sql("UPDATE accounts SET state = 'deactivated' WHERE username = 'carol'")
    picked = a.do("opsadmin", "post", f"/servers/{server}/recovery", json={"account": a.id("carol")})
    assert picked.json()["domain_error"] == "RecoveryTargetUnusable" and admins(a, server) == set()
    self_join = a.do("opsadmin", "post", f"/servers/{server}/recovery", json={"account": a.id("opsadmin")})
    assert self_join.json()["domain_error"] == "RecoveryTargetUnusable"  # bob is usable
    a.sql("UPDATE accounts SET state = 'active' WHERE username = 'carol'")
    assert a.do("opsadmin", "post", f"/servers/{server}/recovery", json={"account": a.id("carol")}).status_code == 204
    s3 = orphan(a, "dave", admin_state="none")
    a.sql("UPDATE accounts SET state = 'deactivated' WHERE username IN ('alice', 'dave')")
    assert a.do("opsadmin", "post", f"/servers/{s3}/recovery", json={"account": a.id("opsadmin")}).status_code == 204
    assert "opsadmin" in admins(a, s3)
    assert a.sql("SELECT count(*) FROM audit_records WHERE action = 'server_recovery' AND target_id = :s"
                 " AND outcome = 'succeeded'", s=s3)[0][0] == 1


def test_t98_a_deactivation_after_the_listing_refuses_the_pick(world) -> None:
    a, _ = world
    server = orphan(a, "bob", admin_state="none")
    listed = a.do("opsadmin", "get", f"/servers/{server}/recovery/members").json()["members"]
    assert a.id("bob") in {m["account_id"] for m in listed}  # the pick was first read here
    a.sql("UPDATE accounts SET state = 'deactivated' WHERE username = 'bob'")  # commits before the recovery
    response = a.do("opsadmin", "post", f"/servers/{server}/recovery", json={"account": a.id("bob")})
    assert response.json()["domain_error"] == "RecoveryTargetUnusable" and admins(a, server) == set()


def test_recovery_by_a_non_instance_administrator_is_refused(world) -> None:
    a, _ = world
    server = orphan(a, "bob", admin_state="none")
    assert a.do("bob", "post", f"/servers/{server}/recovery", json={"account": a.id("bob")}).status_code == 403
    assert a.do("dave", "post", f"/servers/{server}/recovery", json={"account": a.id("dave")}).status_code == 404


# T86, T91
def delete_self(a: Actors, who: str, password: str = PASSWORD):  # noqa: ANN201
    return a.do(who, "delete", "/account", json={"password": password})


def test_t86_account_deletion(world) -> None:
    a, config = world
    server = server_with(a, "bob")
    sole = delete_self(a, "alice")
    assert sole.status_code == 409 and sole.json()["domain_error"] == "ServerRequiresAdministrator"
    from concord.config import RateLimitsConfig
    from concord.ratelimit import RateLimits

    normal = a.application.state.rate_limits
    a.application.state.rate_limits = RateLimits(RateLimitsConfig(sign_in_per_username=1), FixedClock(START))
    wrong = delete_self(a, "alice", "not the right password")
    assert wrong.json()["domain_error"] == "CurrentPasswordIncorrect"
    limited = delete_self(a, "alice")  # the wrong re-entry counted against alice's sign-in limit (ADR 0021)
    assert limited.status_code == 429 and limited.json()["domain_error"] == "RateLimited"
    a.application.state.rate_limits = normal
    a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
    alice = a.id("alice")
    before = len(ledger(config))
    response = delete_self(a, "alice")
    assert response.status_code == 204 and "1970" in response.headers["set-cookie"]
    assert "alice" not in members(a, server)
    assert a.sql("SELECT state, display_name FROM accounts WHERE id = :a", a=alice) == [("deleted", None)]
    assert a.sql("SELECT count(*) FROM sessions WHERE account_id = :a", a=alice)[0][0] == 0
    assert a.sql("SELECT count(*) FROM credentials WHERE account_id = :a", a=alice)[0][0] == 0
    assert ledger(config)[before:] == [("account_delete", {"account": alice})]
    again = a.client.post("/api/v1/registrations", json={"username": "alice", "password": PASSWORD},
                          headers={"Origin": "https://chat.example.test"})
    assert again.json()["domain_error"] == "UsernameAlreadyTaken"  # never reused


def test_t91_an_instance_administrator_cannot_delete_themselves(world) -> None:
    a, config = world
    before = len(ledger(config))
    refused = delete_self(a, "opsadmin")
    assert refused.status_code == 403 and refused.json()["domain_error"] == "InstanceAdministratorDeletionForbidden"
    assert len(ledger(config)) == before
    assert a.sql("SELECT state, instance_administrator FROM accounts WHERE username = 'opsadmin'") == \
        [("active", True)]  # X keeps the account and authority
    grant(a, config, "opsadmin", revoke=True)
    assert delete_self(a, "opsadmin").status_code == 204


def test_t91_deactivation_and_reactivation_are_ledgered_and_audited(world) -> None:
    a, config = world
    path = str(config.settings.ledger.path.parent / "concord.toml")
    runner = CliRunner()
    bob = a.id("bob")
    before = len(ledger(config))
    assert runner.invoke(main, ["account", "deactivate", "--config", path, "--username", "bob"]).exit_code == 0
    assert a.do("bob", "get", "/session").status_code == 401  # sessions ended
    again = runner.invoke(main, ["account", "deactivate", "--config", path, "--username", "bob"])
    assert again.exit_code == 0 and "nothing changed" in again.output
    assert runner.invoke(main, ["account", "reactivate", "--config", path, "--username", "bob"]).exit_code == 0
    assert ledger(config)[before:] == [("account_deactivate", {"account": bob}),
                                       ("account_reactivate", {"account": bob})]
    actions = a.sql("SELECT action, actor_kind FROM audit_records WHERE target_id = :b ORDER BY action", b=bob)
    assert [tuple(r) for r in actions] == [("account_deactivate", "operator"), ("account_reactivate", "operator")]


def test_r6l_a_revoke_racing_the_last_administrators_departure_keeps_one(world) -> None:
    """Instance administrator X is a member holding Member; B is the only member holding Administrator. B leaving and
    X's authority being revoked race: each alone is allowed, both together would leave none (ADM-9)."""
    a, config = world
    a.add("xavier")
    grant(a, config, "xavier")
    server = server_with(a, "xavier")  # alice holds Administrator; xavier is a member instance administrator
    barrier, outcomes = threading.Barrier(2), []
    token = a.do("alice", "get", "/session").json()["csrf_token"]

    def leave() -> None:
        barrier.wait(5)
        outcomes.append(("leave", a.client.delete(f"/api/v1/servers/{server}/membership", headers={
            "Cookie": f"__Host-concord_session={a.cookies['alice']}", "X-CSRF-Token": token}).status_code))

    def revoke() -> None:
        barrier.wait(5)
        try:
            grant(a, config, "xavier", revoke=True)
            outcomes.append(("revoke", 204))
        except OperatorRefusal:
            outcomes.append(("revoke", 409))

    threads = [threading.Thread(target=leave), threading.Thread(target=revoke)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(code for _, code in outcomes) == [204, 409]
    remaining = a.sql("SELECT count(*) FROM memberships m JOIN accounts x ON x.id = m.account_id"
                      " WHERE m.server_id = :s AND (m.position = 'administrator' OR x.instance_administrator)",
                      s=server)[0][0]
    assert remaining == 1


def test_a_password_change_during_deletion_refuses_the_stale_password(world, monkeypatch) -> None:  # noqa: ANN001
    a, _ = world
    import concord.api.account as account_api

    real = account_api.servers_left_without_administrator
    new_hash = a.application.state.hashing.hash("a newer long password here")

    def change_then_lock(connection, account_id, **kw):  # noqa: ANN001, ANN202
        a.sql("UPDATE credentials SET hash = :h WHERE account_id = :a", h=new_hash, a=account_id)
        return real(connection, account_id, **kw)

    monkeypatch.setattr(account_api, "servers_left_without_administrator", change_then_lock)
    response = delete_self(a, "bob")
    assert response.json()["domain_error"] == "CurrentPasswordIncorrect"
    assert a.sql("SELECT state FROM accounts WHERE username = 'bob'")[0][0] == "active"


def test_smoke_channel_creation_racing_a_removal(world) -> None:
    """A smoke test: the barrier makes the two requests overlap, but not always at the crossing point."""
    a, _ = world
    server = server_with(a, "bob")
    tokens = {n: a.do(n, "get", "/session").json()["csrf_token"] for n in ("alice", "bob")}
    barrier, results = threading.Barrier(2), []

    def create() -> None:
        barrier.wait(5)
        results.append(a.client.post(f"/api/v1/servers/{server}/channels", json={"name": "race"}, headers={
            "Cookie": f"__Host-concord_session={a.cookies['bob']}", "X-CSRF-Token": tokens["bob"]}).status_code)

    def remove() -> None:
        barrier.wait(5)
        results.append(a.client.delete(f"/api/v1/servers/{server}/members/{a.id('bob')}", headers={
            "Cookie": f"__Host-concord_session={a.cookies['alice']}", "X-CSRF-Token": tokens["alice"]}).status_code)

    threads = [threading.Thread(target=create), threading.Thread(target=remove)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert 500 not in results and 503 not in results and 204 in results
