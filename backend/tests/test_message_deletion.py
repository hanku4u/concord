"""`04` stage 6's message deletion (F4, P11a, P15a) with `03` stage 5 and the audited previous-version read
(`04` T11, T12's active-store clause, T25, T28, T29, T36; MSG-4, MSG-6, M4a, M4e). Restore is stage 6's rest."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from concord.ledger.storage import FileLedgerStorage
from test_memberships import server_with
from test_messages import ack, dm, events, general, send
from test_servers_channels import Actors, world  # noqa: F401

pytestmark = pytest.mark.db


def ledger(config) -> list:  # noqa: ANN001
    return [(e.action, e.targets, e.deleter) for e in FileLedgerStorage(config.settings.ledger.path).entries()
            if e.kind == "action"]


def edited(a: Actors, who: str, channel: str) -> str:
    message = send(a, who, channel, "first draft words").json()["id"]
    a.do(who, "patch", f"/messages/{message}", json={"body": "second draft words"})
    a.do(who, "patch", f"/messages/{message}", json={"body": "third draft words"})
    return message


# T11, T12, T36
def test_t11_deletion_removes_content_and_versions_and_leaves_a_tombstone(world) -> None:
    a, config = world
    server = server_with(a, "bob")
    channel = general(a, server)
    message = edited(a, "bob", channel)
    before = len(ledger(config))
    assert a.do("bob", "delete", f"/messages/{message}").status_code == 204
    row = a.sql("SELECT body, deleted_at IS NOT NULL, deleter_kind, author_account_id, stream_sequence FROM messages"
                " WHERE id = :m", m=message)[0]
    assert (row[0], row[1], row[2], row[3]) == (None, True, "author", a.id("bob"))
    assert a.sql("SELECT count(*) FROM message_versions WHERE message_id = :m", m=message)[0][0] == 0
    assert [t for _, t in events(a, "channel", channel)].count("message.deleted") == 1
    dump = str(a.sql("SELECT subject, payload FROM events"))
    assert not any(v in dump for v in ("first draft words", "second draft words", "third draft words"))  # T12: no body in any event row
    shown = a.do("bob", "get", f"/channels/{channel}/messages").json()["messages"][0]
    assert shown["deleted"] and shown["body"] is None and shown["author"]["username"] == "bob"
    assert ledger(config)[before:] == [("message_delete", {"message": message}, "author")]


def test_t36_an_edit_after_the_delete_is_not_found_and_writes_nothing(world) -> None:
    """T36's delete-first branch, run in sequence; both writers lock the message row (M4e), so the concurrent
    outcome is the same. The edit-first branch is T11 (an edited message's versions are all removed)."""
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    message = send(a, "bob", channel, "first draft words").json()["id"]
    a.do("bob", "delete", f"/messages/{message}")
    count = len(events(a, "channel", channel))
    late = a.do("bob", "patch", f"/messages/{message}", json={"body": "too late"})
    assert late.status_code == 404 and len(events(a, "channel", channel)) == count
    again = a.do("bob", "delete", f"/messages/{message}")
    assert again.status_code == 404
    assert a.sql("SELECT count(*) FROM messages WHERE id = :m", m=message)[0][0] == 1  # the identifier stays taken


# T25, T28, T29
def test_t28_an_administrators_deletion_is_audited_and_ledgered(world) -> None:
    a, config = world
    server = server_with(a, "bob")
    channel = general(a, server)
    message = edited(a, "bob", channel)
    assert a.do("alice", "delete", f"/messages/{message}").status_code == 204
    record = a.sql("SELECT actor_id, action, target_type, target_id, server_id, outcome FROM audit_records"
                   " WHERE action = 'message_delete_by_administrator'")
    assert [tuple(r) for r in record] == [(a.id("alice"), "message_delete_by_administrator", "message", message,
                                           server, "succeeded")]
    assert ledger(config)[-1] == ("message_delete", {"message": message}, "administrator")
    dump = str(a.sql("SELECT * FROM audit_records"))
    assert not any(v in dump for v in ("first draft words", "second draft words", "third draft words"))  # T29
    columns = {r[0] for r in a.sql("SELECT column_name FROM information_schema.columns"
                                   " WHERE table_name = 'audit_records'")}
    assert columns == {"id", "occurred_at", "actor_kind", "actor_id", "action", "target_type", "target_id",
                       "server_id", "outcome"}  # exactly the A18e fields
    assert a.sql("SELECT occurred_at IS NOT NULL FROM audit_records WHERE target_id = :m", m=message)[0][0]


def test_t28_a_failed_audit_write_fails_the_deletion(world, monkeypatch: pytest.MonkeyPatch) -> None:
    import concord.audit as audit_module

    a, config = world
    server = server_with(a, "bob")
    channel = general(a, server)
    message = send(a, "bob", channel, "keep me").json()["id"]
    before = len(ledger(config))
    monkeypatch.setattr(audit_module, "_INSERT", text("INSERT INTO no_such_audit_table VALUES (1)"))
    failed = a.do("alice", "delete", f"/messages/{message}")
    assert failed.status_code == 500 and failed.json()["domain_error"] == "AuditWriteFailed"
    monkeypatch.undo()
    assert a.sql("SELECT body FROM messages WHERE id = :m", m=message)[0][0] == "keep me"
    assert len(ledger(config)) == before  # no ledger entry (P15a)


def test_a_member_cannot_delete_anothers_message_and_is_recorded(world) -> None:
    a, config = world
    server = server_with(a, "bob", "carol")
    channel = general(a, server)
    message = send(a, "bob", channel).json()["id"]
    before = len(ledger(config))
    refused = a.do("carol", "delete", f"/messages/{message}")
    assert refused.status_code == 403 and len(ledger(config)) == before
    denied = a.sql("SELECT actor_id, outcome FROM audit_records WHERE action = 'message_delete_by_administrator'")
    assert [tuple(r) for r in denied] == [(a.id("carol"), "denied")]


def test_t25_instance_administrator_powers_follow_membership(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    message = edited(a, "bob", channel)
    a.add("insider", instance_admin=True)
    a.join(server, "insider")  # a member instance administrator with no Administrator position
    versions = a.do("insider", "get", f"/messages/{message}/versions")
    assert versions.status_code == 200 and [v["body"] for v in versions.json()["versions"]] == ["first draft words", "second draft words"]
    a.add("outsider", instance_admin=True)
    count = len(events(a, "channel", channel))
    assert a.do("outsider", "get", f"/messages/{message}/versions").status_code == 404
    assert a.do("outsider", "delete", f"/messages/{message}").status_code == 404
    assert len(events(a, "channel", channel)) == count
    assert a.do("insider", "delete", f"/messages/{message}").status_code == 204


def test_previous_versions_are_for_server_administrators_and_audited(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    channel = general(a, server)
    message = edited(a, "bob", channel)
    assert a.do("carol", "get", f"/messages/{message}/versions").status_code == 403
    assert a.do("alice", "get", f"/messages/{message}/versions").status_code == 200
    rows = a.sql("SELECT actor_id, outcome FROM audit_records WHERE action = 'previous_version_view' ORDER BY outcome")
    assert [tuple(r) for r in rows] == [(a.id("carol"), "denied"), (a.id("alice"), "succeeded")]
    assert "first draft words" not in str(a.sql("SELECT * FROM audit_records"))


# Direct messages: the author deletes; nobody else, an instance administrator included (Q13d)
def test_direct_message_deletion(world) -> None:
    a, config = world
    conversation = dm(a, "bob", "opsadmin").json()["id"]
    ack(a, "bob")
    message = a.do("bob", "post", f"/conversations/{conversation}/messages", json={"body": "dm"}).json()["id"]
    assert a.do("opsadmin", "delete", f"/messages/{message}").status_code == 403  # a participant, not the author
    assert a.do("carol", "delete", f"/messages/{message}").status_code == 404
    a.add("otheradmin", instance_admin=True)
    assert a.do("otheradmin", "delete", f"/messages/{message}").status_code == 403  # Q13d, a non-participant
    assert a.sql("SELECT count(*) FROM audit_records WHERE action = 'message_delete_by_administrator'")[0][0] == 0
    assert a.do("bob", "delete", f"/messages/{message}").status_code == 204
    assert ledger(config)[-1] == ("message_delete", {"message": message}, "author")
    shown = a.do("opsadmin", "get", f"/conversations/{conversation}/messages").json()["messages"][0]
    assert shown["deleted"] and shown["body"] is None


def test_an_author_may_still_delete_in_a_read_only_dm(world) -> None:
    from test_registration import PASSWORD

    a, config = world
    conversation = dm(a, "alice", "bob").json()["id"]
    ack(a, "alice")
    message = a.do("alice", "post", f"/conversations/{conversation}/messages", json={"body": "mine"}).json()["id"]
    assert a.do("bob", "delete", "/account", json={"password": PASSWORD}).status_code == 204
    assert a.do("alice", "delete", f"/messages/{message}").status_code == 204  # MSG-4 stands; Q15d stops posting
    assert ledger(config)[-1] == ("message_delete", {"message": message}, "author")
