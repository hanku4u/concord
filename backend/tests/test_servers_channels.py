"""`01` stage 3 with `03` stages 2 and 3: servers, channels, and private channels (T4 to T6, T16, T17, T20,
T22 to T29, T58, T60, T73, T84, T85, T90). Sending (T24, T28) is tested here through `access.can_post`, the check
`04`'s send uses; T61's leave and rejoin are stage 4 and 5's."""

from __future__ import annotations

import threading

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.access import can_post
from concord.app import create_app
from concord.auth import CurrentSession
from concord.clock import FixedClock
from concord.config import RateLimitsConfig
from concord.ledger.storage import FileLedgerStorage
from concord.ratelimit import RateLimits
from test_registration import ORIGIN, PASSWORD, START, do_setup
from test_sessions import call, sign_in, token_for

pytestmark = pytest.mark.db
INSTANCE = "chat.example.test"


class Actors:
    def __init__(self, application, client: TestClient) -> None:  # noqa: ANN001
        self.application, self.client = application, client
        self.cookies: dict[str, str] = {}

    def add(self, name: str, *, instance_admin: bool = False) -> None:
        call(self.client, "post", "/registrations", json={"username": name, "password": PASSWORD},
             headers={"Origin": ORIGIN})
        if instance_admin:
            self.sql("UPDATE accounts SET instance_administrator = true WHERE username = :u", u=name)
        self.cookies[name] = sign_in(self.client, name)

    def sql(self, statement: str, **params):  # noqa: ANN201
        with self.application.state.engine.begin() as c:
            result = c.execute(text(statement), params)
            return result.all() if result.returns_rows else None

    def id(self, name: str) -> str:
        return self.sql("SELECT id FROM accounts WHERE username = :u", u=name)[0][0]

    def do(self, name: str, method: str, path: str, **kw):  # noqa: ANN201
        cookie = self.cookies[name]
        token = token_for(self.client, cookie) if method != "get" else None
        if method == "delete" and "json" in kw:  # httpx's delete() takes no body; the server deletion does
            headers = {"Cookie": f"__Host-concord_session={cookie}", "X-CSRF-Token": token}
            return self.client.request("DELETE", "/api/v1" + path, headers=headers, json=kw["json"])
        return call(self.client, method, path, cookie=cookie, token=token, **kw)

    def join(self, server: str, name: str, position: str = "member") -> None:
        self.sql("INSERT INTO memberships VALUES (:s, :a, :p, now())", s=server, a=self.id(name), p=position)

    def session(self, name: str) -> CurrentSession:
        return CurrentSession("x" * 22, self.id(name), INSTANCE, name, name)


@pytest.fixture
def world(migrated):
    do_setup(migrated)
    application = create_app(migrated)
    with TestClient(application, base_url="https://chat.example.test") as client:
        application.state.clock = FixedClock(START)
        application.state.rate_limits = RateLimits(RateLimitsConfig(sign_in_per_source=1000,
                                                                    sign_in_per_username=1000), FixedClock(START))
        actors = Actors(application, client)
        actors.add("opsadmin", instance_admin=True)
        for name in ("alice", "bob", "carol", "dave"):
            actors.add(name)
        yield actors, migrated


def new_server(a: Actors, owner: str = "opsadmin", name: str = "Ops", first: str = "general") -> str:
    response = a.do(owner, "post", "/servers", json={"name": name, "first_channel": first})
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def new_channel(a: Actors, server: str, who: str, name: str, private: bool = False) -> str:
    response = a.do(who, "post", f"/servers/{server}/channels", json={"name": name, "private": private})
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def sees(a: Actors, who: str, channel: str) -> bool:
    return a.do(who, "get", f"/channels/{channel}").status_code == 200


def posts(a: Actors, who: str, channel: str) -> bool:
    with a.application.state.engine.connect() as c:
        return can_post(c, channel, a.session(who))


def ledger(config) -> list[tuple[str | None, dict]]:  # noqa: ANN001
    return [(e.action, e.targets) for e in FileLedgerStorage(config.settings.ledger.path).entries()
            if e.kind == "action"]


# T4, T16, T58
def test_t4_t58_only_an_instance_administrator_creates_a_server(world) -> None:
    a, _ = world
    refused = a.do("alice", "post", "/servers", json={"name": "Mine", "first_channel": "general"})
    assert refused.status_code == 403 and refused.json()["domain_error"] == "ServerCreationForbidden"
    assert a.sql("SELECT count(*) FROM servers")[0][0] == 0
    new_server(a)
    assert a.sql("SELECT count(*) FROM servers")[0][0] == 1


def test_t16_creation_grants_membership_administrator_and_a_named_channel(world) -> None:
    a, _ = world
    server = a.do("opsadmin", "post", "/servers", json={"name": "  Ops  ", "first_channel": "general"}).json()
    assert server["name"] == "Ops"
    detail = a.do("opsadmin", "get", f"/servers/{server['id']}").json()
    assert [(r["username"], r["position"], r["server_administrator"]) for r in detail["roster"]] == \
        [("opsadmin", "administrator", True)]
    channels = a.do("opsadmin", "get", f"/servers/{server['id']}/channels").json()["channels"]
    assert [(c["name"], c["private"]) for c in channels] == [("general", False)]
    for bad in ("", "   ", "x" * 101, "bad\x07name"):
        response = a.do("opsadmin", "post", "/servers", json={"name": bad, "first_channel": "general"})
        assert response.json()["domain_error"] == "ServerNameInvalid", repr(bad)


# T5, T6, T20, T85
def test_t5_t6_members_create_channels_and_non_members_are_not_found(world) -> None:
    a, _ = world
    server = new_server(a)
    a.join(server, "alice")
    new_channel(a, server, "alice", "random")
    names = [c["name"] for c in a.do("alice", "get", f"/servers/{server}/channels").json()["channels"]]
    assert names == ["general", "random"]
    a.add("opsadmin2", instance_admin=True)  # a non-member instance administrator
    for outsider in ("bob", "opsadmin2"):
        response = a.do(outsider, "post", f"/servers/{server}/channels", json={"name": "x"})
        assert response.status_code == 404 and response.json()["domain_error"] == "NotFound"
    assert a.sql("SELECT count(*) FROM channels WHERE server_id = :s", s=server)[0][0] == 2  # created none


def test_t20_a_member_creates_a_private_channel(world) -> None:
    a, _ = world
    server = new_server(a)
    a.join(server, "alice")
    channel = new_channel(a, server, "alice", "secret", private=True)
    assert a.sql("SELECT private FROM channels WHERE id = :c", c=channel)[0][0] is True


def test_t85_channel_naming_and_management(world) -> None:
    a, _ = world
    server = new_server(a)
    a.join(server, "alice")
    a.join(server, "bob")
    for name, error in (("General", "ChannelNameTaken"), ("dev ops", "ChannelNameInvalid"),
                        ("x" * 81, "ChannelNameInvalid")):
        response = a.do("alice", "post", f"/servers/{server}/channels", json={"name": name})
        assert response.json()["domain_error"] == error, name
    devops = new_channel(a, server, "alice", "dev-ops")
    names = [c["name"] for c in a.do("bob", "get", f"/servers/{server}/channels").json()["channels"]]
    assert names == ["dev-ops", "general"]
    assert a.do("alice", "patch", f"/channels/{devops}", json={"name": "devops"}).status_code == 200
    assert a.do("opsadmin", "patch", f"/channels/{devops}", json={"name": "dev-ops"}).status_code == 200
    refused = a.do("bob", "patch", f"/channels/{devops}", json={"name": "mine"})
    assert refused.status_code == 403 and refused.json()["domain_error"] == "Forbidden"
    taken = a.do("opsadmin", "patch", f"/channels/{devops}", json={"name": "general"})
    assert taken.json()["domain_error"] == "ChannelNameTaken"
    private_switch = a.do("alice", "patch", f"/channels/{devops}", json={"name": "dev-ops", "private": True})
    assert private_switch.status_code == 422  # no operation changes privacy (R4i)


# T17, T90
def test_t17_the_last_channel_cannot_be_deleted(world) -> None:
    a, _ = world
    server = new_server(a)
    general = a.sql("SELECT id FROM channels WHERE server_id = :s", s=server)[0][0]
    refused = a.do("opsadmin", "delete", f"/channels/{general}")
    assert refused.status_code == 409 and refused.json()["domain_error"] == "LastChannelDeletionForbidden"
    assert sees(a, "opsadmin", general)


def test_t17_concurrent_deletions_leave_at_least_one_channel(world) -> None:
    """Both deletions queue on the server-row lock (Q9d); the second then sees one channel left and is refused."""
    a, _ = world
    server = new_server(a)
    other = new_channel(a, server, "opsadmin", "other")
    general = a.sql("SELECT id FROM channels WHERE server_id = :s AND name = 'general'", s=server)[0][0]
    cookie = a.cookies["opsadmin"]
    token = token_for(a.client, cookie)
    results: list[int] = []

    def delete(channel: str) -> None:
        results.append(a.client.delete(f"/api/v1/channels/{channel}",
                                       headers={"Cookie": f"__Host-concord_session={cookie}",
                                                "X-CSRF-Token": token}).status_code)

    holder = a.application.state.engine.connect()
    holder.execute(text("SELECT 1 FROM servers WHERE id = :s FOR UPDATE"), {"s": server})
    threads = [threading.Thread(target=delete, args=(c,)) for c in (general, other)]
    try:
        for t in threads:
            t.start()
        with a.application.state.engine.connect() as watch:
            for _ in range(2000):  # until both requests are blocked on the held lock
                waiting = watch.execute(text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
                                             " AND datname = current_database()")).scalar_one()
                watch.rollback()
                if waiting >= 2:
                    break
                threading.Event().wait(0.005)
        assert waiting >= 2
    finally:
        holder.rollback()  # always release, so a failed wait fails the test instead of hanging it
        holder.close()
        for t in threads:
            t.join()
    assert sorted(results) == [204, 409]
    assert a.sql("SELECT count(*) FROM channels WHERE server_id = :s", s=server)[0][0] == 1


def test_t90_channel_deletion_removes_grants_and_is_ledgered_and_audited(world) -> None:
    a, config = world
    server = new_server(a)
    for name in ("alice", "bob", "carol"):
        a.join(server, name)
    secret = new_channel(a, server, "alice", "secret", private=True)
    assert a.do("alice", "post", f"/channels/{secret}/access/{a.id('bob')}").status_code == 204
    open_channel = new_channel(a, server, "alice", "open")
    refused = a.do("carol", "delete", f"/channels/{open_channel}")
    assert refused.status_code == 403
    before = len(ledger(config))
    assert a.do("alice", "delete", f"/channels/{secret}").status_code == 204
    assert a.sql("SELECT count(*) FROM channel_grants")[0][0] == 0
    assert ledger(config)[before:] == [("channel_delete", {"channel": secret, "server": server})]
    audit = a.sql("SELECT actor_id, target_id, server_id, outcome FROM audit_records WHERE action = 'channel_delete'"
                  " ORDER BY outcome DESC")
    assert [tuple(r) for r in audit] == [(a.id("alice"), secret, server, "succeeded"),
                                         (a.id("carol"), open_channel, server, "denied")]  # carol's refusal (R6p)
    assert sees(a, "carol", open_channel)  # nothing changed
    assert a.do("opsadmin", "delete", f"/channels/{open_channel}").status_code == 204  # an administrator may too


# T22 to T29
def test_t22_t24_t25_t28_visibility_and_posting(world) -> None:
    a, _ = world
    server = new_server(a)
    for name in ("alice", "bob", "carol"):
        a.join(server, name)
    a.join(server, "dave", "administrator")
    secret = new_channel(a, server, "alice", "secret", private=True)
    a.do("alice", "post", f"/channels/{secret}/access/{a.id('bob')}")
    expected = {"alice": True, "bob": True, "dave": True, "carol": False}
    for who, visible in expected.items():
        assert sees(a, who, secret) is visible, who
        assert posts(a, who, secret) is visible, who
    listed = [c["name"] for c in a.do("carol", "get", f"/servers/{server}/channels").json()["channels"]]
    assert "secret" not in listed
    general = a.sql("SELECT id FROM channels WHERE server_id = :s AND name = 'general'", s=server)[0][0]
    assert sees(a, "carol", general) and posts(a, "carol", general)  # T25, T28
    a.add("eve")
    assert not posts(a, "eve", general)  # a non-member who is not an instance administrator
    a.add("opsadmin2", instance_admin=True)
    for outsider in ("opsadmin2",):
        assert a.do(outsider, "get", f"/channels/{general}").status_code == 404  # T60
    with a.application.state.engine.connect() as c:
        assert not can_post(c, general, CurrentSession("x" * 22, a.id("opsadmin2"), INSTANCE, "opsadmin2", "opsadmin2"))


def test_t23_private_channel_membership_management(world) -> None:
    a, _ = world
    server = new_server(a)
    for name in ("alice", "bob", "carol"):
        a.join(server, name)
    secret = new_channel(a, server, "alice", "secret", private=True)
    assert a.do("alice", "post", f"/channels/{secret}/access/{a.id('bob')}").status_code == 204
    assert a.do("opsadmin", "post", f"/channels/{secret}/access/{a.id('carol')}").status_code == 204
    assert sees(a, "bob", secret) and sees(a, "carol", secret)
    refused = a.do("bob", "post", f"/channels/{secret}/access/{a.id('dave')}")
    assert refused.status_code == 403 and refused.json()["domain_error"] == "Forbidden"  # R4b
    assert a.do("bob", "delete", f"/channels/{secret}/access/{a.id('carol')}").status_code == 403
    assert a.do("alice", "delete", f"/channels/{secret}/access/{a.id('bob')}").status_code == 204
    assert a.do("opsadmin", "delete", f"/channels/{secret}/access/{a.id('carol')}").status_code == 204
    assert not sees(a, "bob", secret) and not sees(a, "carol", secret)
    outsider = a.do("alice", "post", f"/channels/{secret}/access/{a.id('dave')}")
    assert outsider.status_code == 403 and outsider.json()["domain_error"] == "NotAMember"
    changes = a.sql("SELECT outcome, count(*) FROM audit_records WHERE action = 'private_channel_access_change'"
                    " GROUP BY outcome ORDER BY outcome")
    assert [tuple(r) for r in changes] == [("denied", 3), ("succeeded", 4)]  # bob twice, and NotAMember (R6p)


def test_t26_t29_revoke_and_restore_a_non_administrator_creator(world) -> None:
    a, _ = world
    server = new_server(a)
    a.join(server, "alice")
    secret = new_channel(a, server, "alice", "secret", private=True)
    assert a.do("alice", "delete", f"/channels/{secret}/creator-access").status_code == 403  # not an administrator
    assert a.do("opsadmin", "delete", f"/channels/{secret}/creator-access").status_code == 204
    assert a.do("alice", "get", f"/channels/{secret}").status_code == 404
    assert not posts(a, "alice", secret)
    assert a.do("alice", "post", f"/channels/{secret}/access/{a.id('opsadmin')}").status_code == 404
    assert sees(a, "opsadmin", secret)
    assert a.do("opsadmin", "post", f"/channels/{secret}/creator-access").status_code == 204
    assert sees(a, "alice", secret) and posts(a, "alice", secret)
    a.join(server, "bob")
    assert a.do("alice", "post", f"/channels/{secret}/access/{a.id('bob')}").status_code == 204


def test_t27_administrators_control_collectively_after_the_creator_leaves(world) -> None:
    a, _ = world
    server = new_server(a)
    for name in ("alice", "bob"):
        a.join(server, name)
    a.join(server, "dave", "administrator")
    secret = new_channel(a, server, "alice", "secret", private=True)
    a.sql("DELETE FROM memberships WHERE server_id = :s AND account_id = :a", s=server, a=a.id("alice"))
    assert a.sql("SELECT creator_account_id FROM channels WHERE id = :c", c=secret)[0][0] is None  # no transfer
    assert a.do("opsadmin", "post", f"/channels/{secret}/access/{a.id('bob')}").status_code == 204
    assert a.do("dave", "delete", f"/channels/{secret}/access/{a.id('bob')}").status_code == 204
    assert sees(a, "opsadmin", secret) and sees(a, "dave", secret)


def test_t73_a_creator_who_is_a_server_administrator_cannot_be_revoked(world) -> None:
    a, _ = world
    server = new_server(a)
    a.join(server, "alice", "administrator")
    a.add("opsadmin2", instance_admin=True)
    a.join(server, "opsadmin2")
    by_admin = new_channel(a, server, "alice", "admins", private=True)
    by_ia = new_channel(a, server, "opsadmin2", "ops", private=True)
    for channel in (by_admin, by_ia):
        refused = a.do("opsadmin", "delete", f"/channels/{channel}/creator-access")
        assert refused.status_code == 403 and refused.json()["domain_error"] == "Forbidden"
    assert a.sql("SELECT bool_or(creator_access_revoked) FROM channels")[0][0] is False
    assert sees(a, "alice", by_admin) and sees(a, "opsadmin2", by_ia)
    assert a.do("opsadmin2", "post", f"/channels/{by_ia}/access/{a.id('alice')}").status_code == 204  # still manages
    denied = a.sql("SELECT count(*) FROM audit_records WHERE outcome = 'denied'")[0][0]
    assert denied == 2  # each refused revoke (03's SRV-7 row)
    a.sql("UPDATE memberships SET position = 'member' WHERE account_id = :a", a=a.id("alice"))  # demoted
    a.join(server, "bob")
    assert a.do("alice", "post", f"/channels/{by_admin}/access/{a.id('bob')}").status_code == 204  # still manages
    assert a.do("opsadmin", "delete", f"/channels/{by_admin}/creator-access").status_code == 204
    assert not sees(a, "alice", by_admin)


# T60, T84
def test_t60_a_non_member_instance_administrator_is_not_found(world) -> None:
    a, _ = world
    server = new_server(a)
    a.add("opsadmin2", instance_admin=True)
    for method, path, body in (("get", f"/servers/{server}", None), ("get", f"/servers/{server}/channels", None),
                               ("patch", f"/servers/{server}", {"name": "Mine"})):
        response = a.do("opsadmin2", method, path, json=body) if body else a.do("opsadmin2", method, path)
        assert response.status_code == 404, path
    assert [s["id"] for s in a.do("opsadmin2", "get", "/servers").json()["servers"]] == []
    a.join(server, "opsadmin2")  # a member instance administrator holds the ADM-4 powers without an appointment
    assert a.do("opsadmin2", "patch", f"/servers/{server}", json={"name": "Renamed"}).status_code == 200


def test_t84_server_rename_and_deletion(world) -> None:
    a, config = world
    server = new_server(a)
    a.join(server, "alice")
    new_channel(a, server, "alice", "random", private=True)
    assert a.do("alice", "patch", f"/servers/{server}", json={"name": "Mine"}).status_code == 403
    assert a.do("alice", "delete", f"/servers/{server}", json={"confirm_name": "Ops"}).status_code == 403
    assert a.do("opsadmin", "patch", f"/servers/{server}", json={"name": "Operations"}).json()["name"] == "Operations"
    mismatch = a.do("opsadmin", "delete", f"/servers/{server}", json={"confirm_name": "Ops"})
    assert mismatch.status_code == 422 and mismatch.json()["domain_error"] == "ServerNameConfirmationMismatch"
    assert a.sql("SELECT count(*) FROM servers")[0][0] == 1  # nothing changed
    denied = a.sql("SELECT actor_id FROM audit_records WHERE action = 'server_delete' AND outcome = 'denied'"
                   " ORDER BY occurred_at")
    assert sorted(r[0] for r in denied) == sorted([a.id("alice"), a.id("opsadmin")])  # T72: each refusal recorded
    assert not a.sql("SELECT 1 FROM audit_records WHERE action NOT IN ('server_delete')"
                     " AND actor_id = :a", a=a.id("alice"))  # the refused rename is not an audited action
    before = len(ledger(config))
    assert a.do("opsadmin", "delete", f"/servers/{server}", json={"confirm_name": "  Operations "}).status_code == 204
    for table in ("servers", "channels", "memberships", "channel_grants"):
        assert a.sql(f"SELECT count(*) FROM {table}")[0][0] == 0, table
    assert ledger(config)[before:] == [("server_delete", {"server": server})]
    assert a.sql("SELECT target_id FROM audit_records WHERE action = 'server_delete' AND outcome = 'succeeded'"
                 )[0][0] == server


def test_a_revoked_creator_cannot_keep_access_through_a_grant(world) -> None:
    a, _ = world
    server = new_server(a)
    a.join(server, "alice")
    secret = new_channel(a, server, "alice", "secret", private=True)
    self_grant = a.do("alice", "post", f"/channels/{secret}/access/{a.id('alice')}")
    assert self_grant.status_code == 403  # the creator is not a grant target
    a.sql("INSERT INTO channel_grants VALUES (:c, :s, :a, now())", c=secret, s=server, a=a.id("alice"))  # forced
    assert a.do("opsadmin", "delete", f"/channels/{secret}/creator-access").status_code == 204
    assert not sees(a, "alice", secret) and not posts(a, "alice", secret)
    listed = [c["name"] for c in a.do("alice", "get", f"/servers/{server}/channels").json()["channels"]]
    assert "secret" not in listed


def test_removing_access_for_a_non_member_is_not_a_member(world) -> None:
    a, _ = world
    server = new_server(a)
    a.join(server, "alice")
    secret = new_channel(a, server, "alice", "secret", private=True)
    response = a.do("alice", "delete", f"/channels/{secret}/access/{a.id('bob')}")
    assert response.status_code == 403 and response.json()["domain_error"] == "NotAMember"


def test_managing_access_on_a_non_private_channel_is_not_found_for_everyone(world) -> None:
    a, _ = world
    server = new_server(a)
    a.join(server, "alice")
    a.join(server, "bob")
    general = a.sql("SELECT id FROM channels WHERE server_id = :s", s=server)[0][0]
    for who in ("opsadmin", "alice"):
        assert a.do(who, "post", f"/channels/{general}/access/{a.id('bob')}").status_code == 404


def test_a_ledger_failure_during_deletion_is_not_a_denied_record(world, monkeypatch) -> None:  # noqa: ANN001
    from concord.ledger.storage import LedgerStorageError

    a, _ = world
    server = new_server(a)
    other = new_channel(a, server, "opsadmin", "other")

    def refuse(entry) -> None:  # noqa: ANN001
        raise LedgerStorageError("refused")

    monkeypatch.setattr(a.application.state.ledger_writer.storage, "append", refuse)
    response = a.do("opsadmin", "delete", f"/channels/{other}")
    assert response.status_code == 503 and response.json()["domain_error"] == "DeletionLedgerUnavailable"
    assert not a.sql("SELECT 1 FROM audit_records WHERE action = 'channel_delete'")
    assert sees(a, "opsadmin", other)
