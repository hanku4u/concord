"""`04` stage 9 with `03` stage 5 and `01` stage 6: the instance administrator's direct-message view and DM version
reads (DM-2, MSG-2, AUD-1 to AUD-5; ADR 0020 R6b, M5d, Q13d; `03` T31, T48, T49; `01` T47)."""

from __future__ import annotations

import pytest

from test_memberships import server_with
from test_messages import ack, dm
from test_servers_channels import Actors, world  # noqa: F401

pytestmark = pytest.mark.db


def conversation_between(a: Actors, who: str, peer: str, *bodies: str) -> str:
    conversation = dm(a, who, peer).json()["id"]
    ack(a, who)
    for body in bodies:
        assert a.do(who, "post", f"/conversations/{conversation}/messages", json={"body": body}).status_code == 201
    return conversation


def view(a: Actors, who: str, first: str, second: str):  # noqa: ANN201
    return a.do(who, "get", f"/admin/direct-messages?accounts={a.id(first)},{a.id(second)}")


def records(a: Actors, action: str) -> list[tuple]:
    return [tuple(r) for r in a.sql("SELECT actor_id, target_type, target_id, outcome FROM audit_records"
                                    " WHERE action = :x ORDER BY occurred_at, id", x=action)]


# `03` T31 and T48
def test_t31_t48_an_instance_administrator_views_a_named_pair_and_it_is_audited(world) -> None:
    a, _ = world
    conversation = conversation_between(a, "bob", "carol", "a private word between us")
    for order in (("bob", "carol"), ("carol", "bob")):  # either order names the same pair
        response = view(a, "opsadmin", *order)
        assert response.status_code == 200
        body = response.json()
        assert body["conversation_id"] == conversation
        assert [m["body"] for m in body["messages"]] == ["a private word between us"]
        assert {p["account_id"] for p in body["participants"]} == {a.id("bob"), a.id("carol")}
    logged = records(a, "dm_view_by_instance_administrator")
    assert logged == [(a.id("opsadmin"), "conversation", conversation, "succeeded")] * 2  # identical rows
    assert "private word" not in str(a.sql("SELECT * FROM audit_records"))  # no content (AUD-2)
    assert a.do("bob", "get", f"/conversations/{conversation}/messages").status_code == 200
    assert len(records(a, "dm_view_by_instance_administrator")) == 2  # a participant's read writes none
    message = body["messages"][0]["id"]
    assert a.do("opsadmin", "delete", f"/messages/{message}").status_code == 403  # no DM deletion (Q13d)


def test_a_pair_with_no_conversation_is_refused_and_still_recorded(world) -> None:
    a, _ = world
    server_with(a, "bob")  # sharing a server does not make a conversation
    response = view(a, "opsadmin", "bob", "carol")
    assert response.status_code == 404 and response.json()["domain_error"] == "NotFound"
    assert sorted(records(a, "dm_view_by_instance_administrator")) == sorted(
        [(a.id("opsadmin"), "account", a.id("bob"), "denied"), (a.id("opsadmin"), "account", a.id("carol"), "denied")])


def test_a_caller_without_the_authority_is_refused_and_recorded(world) -> None:
    a, _ = world
    conversation_between(a, "bob", "carol", "between us only")
    response = view(a, "bob", "bob", "carol")  # even a participant uses the participant read, not this one
    assert response.status_code == 403 and response.json()["domain_error"] == "Forbidden"
    assert all(r[3] == "denied" for r in records(a, "dm_view_by_instance_administrator"))
    a.sql("UPDATE accounts SET instance_administrator = false WHERE username = 'opsadmin'")  # revoked meanwhile
    assert view(a, "opsadmin", "bob", "carol").status_code == 403  # authority is read on every request


@pytest.mark.parametrize("accounts", ["", "one", "a,b,c", "not-an-id,also-not"])
def test_a_malformed_pair_is_a_validation_failure_and_writes_nothing(world, accounts: str) -> None:
    a, _ = world
    response = a.do("opsadmin", "get", f"/admin/direct-messages?accounts={accounts}")
    assert response.status_code == 422
    assert records(a, "dm_view_by_instance_administrator") == []


def test_the_view_pages_like_the_participant_read(world) -> None:
    a, _ = world
    conversation_between(a, "bob", "carol", *(f"message number {i}" for i in range(3)))
    first = a.do("opsadmin", "get", f"/admin/direct-messages?accounts={a.id('bob')},{a.id('carol')}&limit=2").json()
    assert len(first["messages"]) == 2 and first["next_before"] is not None
    rest = a.do("opsadmin", "get", f"/admin/direct-messages?accounts={a.id('bob')},{a.id('carol')}"
                                   f"&limit=2&before={first['next_before']}").json()
    assert len(rest["messages"]) == 1 and rest["next_before"] is None


# `01` T47 and `03` T49
def test_t47_t49_only_an_instance_administrator_reads_a_dms_previous_versions(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "dave")  # alice administers it, so she is a server administrator
    conversation = conversation_between(a, "bob", "carol", "my first draft words")
    message = a.sql("SELECT id FROM messages WHERE conversation_id = :c", c=conversation)[0][0]
    assert a.do("bob", "patch", f"/messages/{message}", json={"body": "my second draft words"}).status_code == 200
    read = a.do("opsadmin", "get", f"/messages/{message}/versions")
    assert read.status_code == 200 and [v["body"] for v in read.json()["versions"]] == ["my first draft words"]
    assert a.do("bob", "get", f"/messages/{message}/versions").status_code == 403  # the author
    assert a.do("carol", "get", f"/messages/{message}/versions").status_code == 403  # the other participant
    assert a.do("alice", "get", f"/messages/{message}/versions").status_code == 404  # a server administrator
    assert a.do("dave", "get", f"/messages/{message}/versions").status_code == 404  # an ordinary member
    logged = records(a, "previous_version_view")  # one clock instant: compare without order
    assert [r for r in logged if r[3] == "succeeded"] == [(a.id("opsadmin"), "message", message, "succeeded")]
    denied = sorted(r[0] for r in logged if r[3] == "denied")
    assert denied == sorted(a.id(n) for n in ("bob", "carol", "alice", "dave"))
    assert "draft words" not in str(a.sql("SELECT * FROM audit_records"))
    assert server  # the fixture server only gives alice and dave their positions


def test_the_view_fails_if_its_record_cannot_be_written(world, monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy import text

    import concord.audit as audit

    a, _ = world
    conversation_between(a, "bob", "carol", "must not leak unaudited")
    monkeypatch.setattr(audit, "_INSERT", text("INSERT INTO no_such_table VALUES (1)"))  # the write fails (AUD-4)
    response = view(a, "opsadmin", "bob", "carol")
    assert response.status_code >= 500 and "must not leak" not in response.text
    assert response.json()["domain_error"] == "AuditWriteFailed"


# `04` T27: AUD-4 for the version read, server and direct messages alike
@pytest.mark.parametrize("kind", ["server", "direct"])
def test_t27_a_version_read_fails_if_its_record_cannot_be_written(world, kind: str,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy import text

    import concord.audit as audit
    from test_messages import general, send

    a, _ = world
    if kind == "server":
        message = send(a, "bob", general(a, server_with(a, "bob")), "an unaudited draft").json()["id"]
        editor, reader = "bob", "alice"
    else:
        conversation = conversation_between(a, "bob", "carol", "an unaudited draft")
        message = a.sql("SELECT id FROM messages WHERE conversation_id = :c", c=conversation)[0][0]
        editor, reader = "bob", "opsadmin"
    assert a.do(editor, "patch", f"/messages/{message}", json={"body": "the edited text"}).status_code == 200
    monkeypatch.setattr(audit, "_INSERT", text("INSERT INTO no_such_table VALUES (1)"))
    response = a.do(reader, "get", f"/messages/{message}/versions")
    assert response.status_code >= 500 and response.json()["domain_error"] == "AuditWriteFailed"
    assert "unaudited draft" not in response.text


def test_t49_a_refused_dm_version_read_changes_nothing(world) -> None:
    a, _ = world
    conversation = conversation_between(a, "bob", "carol", "the original words")
    message = a.sql("SELECT id FROM messages WHERE conversation_id = :c", c=conversation)[0][0]
    a.do("bob", "patch", f"/messages/{message}", json={"body": "the replacement words"})
    before = a.sql("SELECT body, edited_at, deleted_at FROM messages WHERE id = :m", m=message), \
        a.sql("SELECT version, body, replaced_at FROM message_versions WHERE message_id = :m", m=message)
    assert a.do("carol", "get", f"/messages/{message}/versions").status_code == 403
    assert a.do("dave", "get", f"/messages/{message}/versions").status_code == 404
    after = a.sql("SELECT body, edited_at, deleted_at FROM messages WHERE id = :m", m=message), \
        a.sql("SELECT version, body, replaced_at FROM message_versions WHERE message_id = :m", m=message)
    assert after == before
