"""`04` stages 1 and 2 with `03` stage 5's send and edit rules and `01` stage 6's limits: the message and event model,
per-stream order, channel and direct messages (`04` T1, T3 to T5, T7, T8, T17, T18, T38's length clause, T43;
`01` T38, T39, T41, T86's attribution; RT-7). Deletion is the next stage's."""

from __future__ import annotations

import threading
from datetime import timedelta

import pytest
import sqlalchemy.exc
from sqlalchemy import text

from concord.events import emit
from concord.messages import write
from test_memberships import server_with
from test_registration import PASSWORD
from test_servers_channels import Actors, world  # noqa: F401

pytestmark = pytest.mark.db


def general(a: Actors, server: str) -> str:
    return a.sql("SELECT id FROM channels WHERE server_id = :s AND name = 'general'", s=server)[0][0]


def send(a: Actors, who: str, channel: str, body: str = "hello"):  # noqa: ANN201
    return a.do(who, "post", f"/channels/{channel}/messages", json={"body": body})


def events(a: Actors, kind: str, stream: str) -> list[tuple[int, str]]:
    return [tuple(r) for r in a.sql("SELECT stream_sequence, event_type FROM events WHERE stream_kind = :k AND"
                                    " stream_id = :s ORDER BY stream_sequence", k=kind, s=stream)]


def dm(a: Actors, who: str, peer: str):  # noqa: ANN201
    return a.do(who, "post", "/conversations", json={"username": peer})


def ack(a: Actors, who: str) -> None:
    assert a.do(who, "post", "/account/notice-acknowledgements").status_code == 204


# T1, T3
def test_t1_a_message_and_its_event_commit_together(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    sent = send(a, "bob", channel, "first")
    assert sent.status_code == 201
    message = sent.json()
    assert message["body"] == "first" and message["author"]["username"] == "bob"
    assert a.sql("SELECT body, stream_sequence FROM messages WHERE id = :m", m=message["id"]) == \
        [("first", message["stream_sequence"])]
    assert events(a, "channel", channel) == [(1, "message.created")]
    payloads = str(a.sql("SELECT subject, payload FROM events"))
    assert "first" not in payloads  # no body in the log (RT-4)


def test_t1_t3_a_failure_after_the_event_leaves_nothing_and_restores_the_counter(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    with a.application.state.engine.connect() as c:
        write(c, instance="chat.example.test", kind="channel", container=channel, author=a.id("bob"), body="x",
              now=a.application.state.clock.now())
        c.rollback()  # a forced failure after the event insert
    assert a.sql("SELECT count(*) FROM messages")[0][0] == 0 and events(a, "channel", channel) == []
    send(a, "bob", channel)
    assert events(a, "channel", channel) == [(1, "message.created")]  # the rolled-back counter left no hole


# T4, T5
def test_t4_a_delayed_commit_cannot_be_overtaken_by_a_lower_counter(world) -> None:
    """The second writer waits on the stream's counter row itself (D1), not on any channel lock."""
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    engine, clock = a.application.state.engine, a.application.state.clock
    first = engine.connect()
    write(first, instance="chat.example.test", kind="channel", container=channel, author=a.id("bob"), body="1",
          now=clock.now())  # holds the stream's counter row, not yet committed

    def second() -> None:
        with engine.connect() as c:
            write(c, instance="chat.example.test", kind="channel", container=channel, author=a.id("bob"), body="2",
                  now=clock.now())
            c.commit()

    thread = threading.Thread(target=second)
    thread.start()
    blocked_on_streams = 0
    try:
        with engine.connect() as watch:
            for _ in range(2000):
                blocked_on_streams = watch.execute(text(
                    "SELECT count(*) FROM pg_locks l JOIN pg_class r ON r.oid = l.relation"
                    " WHERE NOT l.granted AND r.relname = 'streams'")).scalar_one() + watch.execute(text(
                    "SELECT count(*) FROM pg_locks w JOIN pg_locks h ON h.transactionid = w.transactionid"
                    " AND h.granted AND NOT w.granted WHERE w.locktype = 'transactionid'")).scalar_one()
                watch.rollback()
                if blocked_on_streams:
                    break
                threading.Event().wait(0.005)
        assert blocked_on_streams  # the second writer is waiting for the first's counter row
    finally:
        first.commit()
        first.close()
        thread.join()
    rows = a.sql("SELECT body, stream_sequence FROM messages ORDER BY stream_sequence")
    assert [tuple(r) for r in rows] == [("1", 1), ("2", 2)]  # no lower counter after a higher one


def test_t5_streams_are_independent_and_contiguous_under_concurrency(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    one = general(a, server)
    two = a.do("alice", "post", f"/servers/{server}/channels", json={"name": "two"}).json()["id"]
    token = a.do("bob", "get", "/session").json()["csrf_token"]

    def burst(channel: str) -> None:
        for i in range(10):
            a.client.post(f"/api/v1/channels/{channel}/messages", json={"body": str(i)}, headers={
                "Cookie": f"__Host-concord_session={a.cookies['bob']}", "X-CSRF-Token": token})

    threads = [threading.Thread(target=burst, args=(c,)) for c in (one, two, one)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert [s for s, _ in events(a, "channel", one)] == list(range(1, 21))
    assert [s for s, _ in events(a, "channel", two)] == list(range(1, 11))


def test_events_are_immutable_rows_unique_per_stream_position(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    send(a, "bob", channel)
    with a.application.state.engine.connect() as c, pytest.raises(sqlalchemy.exc.IntegrityError):
        emit(c, instance="chat.example.test", kind="channel", stream_id=channel, event_type="message.created",
             occurred_at=a.application.state.clock.now(), actor=None, subject={}, sequence=1)


# T7, T8, edit rules
def test_t7_t8_the_edit_window(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    message = send(a, "bob", channel, "first draft words").json()["id"]
    clock = a.application.state.clock
    clock.advance(timedelta(hours=24) - timedelta(seconds=1))
    edited = a.do("bob", "patch", f"/messages/{message}", json={"body": "second draft words"})
    assert edited.status_code == 200 and edited.json()["body"] == "second draft words" and edited.json()["edited_at"]
    assert a.sql("SELECT version, body FROM message_versions WHERE message_id = :m", m=message) == [(1, "first draft words")]
    assert events(a, "channel", channel) == [(1, "message.created"), (2, "message.edited")]
    for step in (timedelta(seconds=1), timedelta(seconds=1)):
        clock.advance(step)
        refused = a.do("bob", "patch", f"/messages/{message}", json={"body": "third draft words"})
        assert refused.status_code == 409 and refused.json()["domain_error"] == "EditWindowExpired"
    assert a.sql("SELECT body FROM messages WHERE id = :m", m=message)[0][0] == "second draft words"
    assert len(events(a, "channel", channel)) == 2
    assert a.sql("SELECT count(*) FROM message_versions WHERE message_id = :m", m=message)[0][0] == 1
    assert "first draft words" not in str(a.sql("SELECT payload FROM events")) and "second draft words" not in str(a.sql("SELECT payload FROM events"))
    history = a.do("bob", "get", f"/channels/{channel}/messages").json()["messages"]
    assert [m["stream_sequence"] for m in history] == [1]  # an edit does not reorder the message (P5)


def test_nobody_edits_another_accounts_message(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    message = send(a, "bob", channel).json()["id"]
    refused = a.do("alice", "patch", f"/messages/{message}", json={"body": "admin edit"})
    assert refused.status_code == 403  # an administrator included (Q13c)


def test_r7a_an_author_who_lost_access_cannot_edit(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    secret = a.do("alice", "post", f"/servers/{server}/channels", json={"name": "s", "private": True}).json()["id"]
    a.do("alice", "post", f"/channels/{secret}/access/{a.id('bob')}")
    message = send(a, "bob", secret).json()["id"]
    a.do("alice", "delete", f"/channels/{secret}/access/{a.id('bob')}")
    assert a.do("bob", "patch", f"/messages/{message}", json={"body": "x"}).status_code == 404


# T18, T38
def test_t18_an_unauthorized_send_writes_nothing(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    secret = a.do("alice", "post", f"/servers/{server}/channels", json={"name": "s", "private": True}).json()["id"]
    refused = send(a, "carol", secret)
    assert refused.status_code == 404 and refused.json()["domain_error"] == "NotFound"
    conversation = dm(a, "alice", "bob").json()["id"]
    outsider = a.do("carol", "post", f"/conversations/{conversation}/messages", json={"body": "hi"})
    assert outsider.status_code == 404
    unacknowledged = a.do("alice", "post", f"/conversations/{conversation}/messages", json={"body": "hi"})
    assert unacknowledged.status_code == 403
    assert unacknowledged.json()["domain_error"] == "DirectMessageNoticeNotAcknowledged"
    assert a.sql("SELECT count(*) FROM messages")[0][0] == 0
    assert a.sql("SELECT count(*) FROM events WHERE stream_kind IN ('channel', 'conversation')")[0][0] == 0
    ack(a, "alice")
    assert a.do("alice", "get", "/session").json()["dm_notice_acknowledged"] is True
    assert a.do("alice", "post", f"/conversations/{conversation}/messages", json={"body": "hi"}).status_code == 201


def test_t38_the_body_length_limit(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    assert send(a, "bob", channel, "é" * 4000).status_code == 201
    refused = send(a, "bob", channel, "é" * 4001)
    assert refused.status_code == 422 and refused.json()["domain_error"] == "MessageTooLong"
    source = "# not a heading\n\n**bold** <script>x</script>"
    assert send(a, "bob", channel, source).json()["body"] == source  # stored as sent (M6g)


# Conversations: T43, T17, Q12, Q15d
def test_t43_conversation_creation_goes_on_personal_streams(world) -> None:
    a, _ = world
    server_with(a, "bob")  # a server alice and bob share
    first = dm(a, "alice", "Bob")
    assert first.status_code == 201
    conversation = first.json()["id"]
    assert events(a, "account", a.id("alice")) == [(1, "conversation.created")]
    assert events(a, "account", a.id("bob")) == [(1, "conversation.created")]
    control = a.sql("SELECT event_type FROM events WHERE stream_kind = 'server' AND event_type LIKE 'conversation%'")
    assert control == []
    again = dm(a, "bob", "alice")  # from the other side: the same conversation
    assert again.status_code == 200 and again.json()["id"] == conversation
    myself = dm(a, "carol", "carol")
    assert myself.status_code == 201 and events(a, "account", a.id("carol")) == [(1, "conversation.created")]
    assert dm(a, "alice", "nobody-here").status_code == 404


def test_conversation_start_is_rate_limited(world) -> None:
    from concord.config import RateLimitsConfig
    from concord.ratelimit import RateLimits

    a, _ = world
    a.application.state.rate_limits = RateLimits(RateLimitsConfig(conversation_start_per_account=2),
                                                 a.application.state.clock)
    dm(a, "alice", "bob")
    dm(a, "alice", "bob")  # a repeat start counts too
    limited = dm(a, "alice", "carol")
    assert limited.status_code == 429 and limited.json()["domain_error"] == "RateLimited"


def test_conversations_list_only_ones_own_without_content(world) -> None:
    a, _ = world
    for peer in ("bob", "carol"):
        dm(a, "alice", peer)
    ack(a, "alice")
    with_bob = dm(a, "alice", "bob").json()["id"]
    a.application.state.clock.advance(timedelta(minutes=1))
    a.do("alice", "post", f"/conversations/{with_bob}/messages", json={"body": "secret words"})
    listing = a.do("alice", "get", "/conversations")
    assert [c["peer"]["username"] for c in listing.json()["conversations"]] == ["bob", "carol"]
    assert "secret words" not in listing.text
    assert [c["peer"]["username"] for c in a.do("dave", "get", "/conversations").json()["conversations"]] == []
    assert a.do("dave", "get", f"/conversations/{with_bob}").status_code == 404


def test_t17_t41_direct_messages_survive_server_membership_changes(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    conversation = dm(a, "bob", "alice").json()["id"]
    ack(a, "bob")
    a.do("bob", "post", f"/conversations/{conversation}/messages", json={"body": "still here"})
    a.do("bob", "delete", f"/servers/{server}/membership")
    for who in ("alice", "bob"):
        page = a.do(who, "get", f"/conversations/{conversation}/messages").json()["messages"]
        assert [m["body"] for m in page] == ["still here"]


def test_01_t38_t39_messages_remain_after_leaving_or_removal(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    channel = general(a, server)
    send(a, "bob", channel, "from bob")
    send(a, "carol", channel, "from carol")
    a.do("bob", "delete", f"/servers/{server}/membership")
    a.do("alice", "delete", f"/servers/{server}/members/{a.id('carol')}")
    bodies = [m["body"] for m in a.do("alice", "get", f"/channels/{channel}/messages").json()["messages"]]
    assert bodies == ["from carol", "from bob"]


def test_q15b_q15d_a_deleted_authors_messages_and_read_only_dm(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    send(a, "bob", channel, "kept")
    conversation = dm(a, "bob", "alice").json()["id"]
    ack(a, "alice")
    mine = a.do("alice", "post", f"/conversations/{conversation}/messages", json={"body": "before"}).json()["id"]
    assert a.do("bob", "delete", "/account", json={"password": PASSWORD}).status_code == 204
    frozen = a.do("alice", "patch", f"/messages/{mine}", json={"body": "edited later"})
    assert frozen.json()["domain_error"] == "ConversationReadOnly"  # read-only: no edit either (Q15d)
    shown = a.do("alice", "get", f"/channels/{channel}/messages").json()["messages"][0]
    assert shown["body"] == "kept" and shown["author"]["display_name"] == "Deleted account"
    assert shown["author"]["username"] is None
    ack(a, "alice")
    before = (a.sql("SELECT count(*) FROM messages")[0][0], a.sql("SELECT count(*) FROM events")[0][0])
    read_only = a.do("alice", "post", f"/conversations/{conversation}/messages", json={"body": "hello?"})
    assert read_only.status_code == 403 and read_only.json()["domain_error"] == "ConversationReadOnly"
    assert (a.sql("SELECT count(*) FROM messages")[0][0], a.sql("SELECT count(*) FROM events")[0][0]) == before
    assert a.do("alice", "get", f"/conversations/{conversation}").json()["read_only"] is True
    assert dm(a, "alice", "bob").status_code == 404  # a deleted username starts nothing


def test_history_pages_newest_first(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    for i in range(5):
        send(a, "bob", channel, str(i))
    first = a.do("bob", "get", f"/channels/{channel}/messages?limit=2").json()
    assert [m["body"] for m in first["messages"]] == ["4", "3"] and first["next_before"] == 4
    second = a.do("bob", "get", f"/channels/{channel}/messages?limit=2&before=4").json()
    assert [m["body"] for m in second["messages"]] == ["2", "1"]
    last = a.do("bob", "get", f"/channels/{channel}/messages?limit=2&before=2").json()
    assert [m["body"] for m in last["messages"]] == ["0"] and last["next_before"] is None


def test_control_events_follow_access_changes(world) -> None:
    import concord.operator as operator_module  # noqa: F401
    from test_memberships import grant
    from test_invitations import accept, code_of

    a, config = world
    server = server_with(a, "bob", "carol")
    a.do("alice", "post", f"/servers/{server}/administrators", json={"account": a.id("bob")})
    a.do("alice", "delete", f"/servers/{server}/administrators/{a.id('bob')}")
    secret = a.do("alice", "post", f"/servers/{server}/channels", json={"name": "x", "private": True}).json()["id"]
    a.do("alice", "post", f"/channels/{secret}/access/{a.id('bob')}")
    a.do("alice", "delete", f"/channels/{secret}/access/{a.id('bob')}")
    a.do("alice", "patch", f"/channels/{secret}", json={"name": "y"})
    a.do("alice", "delete", f"/channels/{secret}")
    accept(a, "dave", code_of(a, "alice", server))
    a.do("dave", "delete", f"/servers/{server}/membership")
    a.do("alice", "delete", f"/servers/{server}/members/{a.id('carol')}")
    grant(a, config, "bob")
    a.do("bob", "delete", "/account", json={"password": PASSWORD})  # refused: an instance administrator
    grant(a, config, "bob", revoke=True)
    a.do("bob", "delete", "/account", json={"password": PASSWORD})
    types = [t for _, t in events(a, "server", server)]
    for expected in ("role.appointed", "role.demoted", "channel.created", "channel_access.granted",
                     "channel_access.removed", "channel.renamed", "channel.deleted", "membership.joined",
                     "membership.left", "membership.removed", "role.instance_authority_changed"):
        assert expected in types, expected
    assert types.count("role.instance_authority_changed") == 2 and types.count("membership.left") == 2
    assert [s for s, _ in events(a, "server", server)] == list(range(1, len(types) + 1))


def test_recovery_and_notice_events(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    a.sql("UPDATE memberships SET position = 'member' WHERE server_id = :s", s=server)
    a.do("opsadmin", "post", f"/servers/{server}/recovery", json={"account": a.id("bob")})
    assert "server.recovered" in [t for _, t in events(a, "server", server)]
    ack(a, "bob")
    ack(a, "bob")  # once only
    assert events(a, "account", a.id("bob")) == [(1, "notice.acknowledged")]
