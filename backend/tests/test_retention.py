"""`04` stage 5: edit-history and event-log retention (T10, T20; MSG-3, P10a, P10b; ADR 0020 M3a, M3b, M3d, Q16b)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from concord import retention
from concord.config import RetentionConfig
from test_memberships import server_with
from test_messages import general, send
from test_realtime import connect, next_event, subscribe
from test_servers_channels import Actors, world  # noqa: F401

pytestmark = pytest.mark.db


def purge(a: Actors) -> retention.Purged:
    state = a.application.state
    return retention.run(state.engine, state.config.settings.retention, state.clock)


def versions(a: Actors, message: str) -> list[str]:
    response = a.do("alice", "get", f"/messages/{message}/versions")
    assert response.status_code == 200
    return [v["body"] for v in response.json()["versions"]]


# T10
def test_t10_previous_versions_expire_at_exactly_the_configured_boundary(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    message = send(a, "bob", channel, "first draft words").json()["id"]
    now = a.application.state.clock.now()
    assert a.do("bob", "patch", f"/messages/{message}", json={"body": "second draft words"}).status_code == 200

    def replaced_ago(age: timedelta) -> None:  # moves the replacement back, rather than 90 days of sessions forward
        a.sql("UPDATE message_versions SET replaced_at = :r WHERE message_id = :m", r=now - age, m=message)

    replaced_ago(timedelta(days=90, seconds=-1))
    assert versions(a, message) == ["first draft words"]
    assert purge(a).versions == 0  # not yet expired
    replaced_ago(timedelta(days=90))  # exactly r + 90 days
    assert versions(a, message) == []  # expired on read, before any purge (Q16b)
    assert purge(a).versions == 1
    assert a.sql("SELECT count(*) FROM message_versions WHERE message_id = :m", m=message)[0][0] == 0
    body = a.sql("SELECT body FROM messages WHERE id = :m", m=message)[0][0]
    assert body == "second draft words"  # the message remains


@pytest.mark.parametrize("days", [0, 3651])
def test_t10_an_out_of_range_edit_history_retention_is_rejected(days: int) -> None:
    with pytest.raises(ValidationError):
        RetentionConfig(edit_history_days=days)


# T20
def test_t20_event_retention_purges_only_the_log(world, caplog: pytest.LogCaptureFixture) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    clock = a.application.state.clock
    message = send(a, "alice", channel, "kept after the purge").json()["id"]
    occurred = a.sql("SELECT occurred_at FROM events WHERE stream_id = :c", c=channel)[0][0]
    clock.advance(occurred + timedelta(days=7, seconds=-1) - clock.now())
    assert purge(a).events == 0
    with connect(a, "bob") as ws:
        ws.receive_json()
        assert subscribe(ws, "channel", channel, after=0)["type"] == "subscribed"
        assert next_event(ws)["stream_sequence"] == 1  # still replayable at t + 7d - 1s
    audits_before = a.sql("SELECT count(*) FROM audit_records")[0][0]
    clock.advance(timedelta(seconds=1))  # exactly t + 7 days
    with caplog.at_level(logging.INFO, logger="concord.retention"):
        assert purge(a).events >= 1
    assert "retention purge removed" in caplog.text  # logged operationally (M3d)
    assert a.sql("SELECT count(*) FROM audit_records")[0][0] == audits_before  # and never audited
    assert a.sql("SELECT count(*) FROM events WHERE stream_id = :c", c=channel)[0][0] == 0
    with connect(a, "bob") as ws:
        ws.receive_json()
        assert subscribe(ws, "channel", channel, after=0)["type"] == "replay_unavailable"  # the client resyncs
    page = a.do("bob", "get", f"/channels/{channel}/messages")
    assert page.status_code == 200 and message in str(page.json())  # history is HTTP's, not the log's (P10a)


def test_t20_an_event_log_retention_below_one_day_is_rejected() -> None:
    with pytest.raises(ValidationError):
        RetentionConfig(event_log_days=0)


def test_retention_is_the_same_for_every_event_type_and_spares_messages(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    send(a, "alice", channel, "a message that stays")
    a.do("alice", "post", f"/servers/{server}/channels", json={"name": "another"})  # a control event too
    kinds = {k for (k,) in a.sql("SELECT DISTINCT stream_kind FROM events")}
    assert {"channel", "server"} <= kinds
    clock = a.application.state.clock
    clock.advance(timedelta(days=7))
    purge(a)
    assert a.sql("SELECT count(*) FROM events")[0][0] == 0  # M3b: no event type is kept longer
    assert a.sql("SELECT count(*) FROM messages")[0][0] >= 1  # a purge deletes no message


def test_the_server_purges_at_startup_before_it_serves(migrated) -> None:
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from concord.app import create_app
    from concord.db.engine import make_engine
    from concord.events import emit
    from test_registration import do_setup

    do_setup(migrated)
    engine = make_engine(migrated.settings.database, "runtime")
    with engine.begin() as c:  # an event far older than any retention, left by an earlier run
        account, instance = c.execute(text("SELECT id, instance FROM accounts")).one()
        old = emit(c, instance=instance, kind="account", stream_id=account, event_type="account.test", actor=None,
                   occurred_at=datetime.now(UTC) - timedelta(days=30), subject={})
    with TestClient(create_app(migrated), base_url="https://chat.example.test"):
        with engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM events WHERE id = :e"), {"e": old.id}).scalar_one() == 0
    engine.dispose()


# P10b: a purge never makes delivery skip an event silently
def test_p10b_a_hole_purged_mid_stream_closes_with_resync_required(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    for body in ("one body", "two body", "three body"):
        send(a, "alice", channel, body)
    # A purge can leave a hole, because occurred_at is not monotonic in the counter.
    a.sql("DELETE FROM events WHERE stream_id = :c AND stream_sequence = 2", c=channel)
    with connect(a, "bob") as ws:
        ws.receive_json()
        assert subscribe(ws, "channel", channel, after=0)["type"] == "subscribed"  # the oldest row is still 1
        with pytest.raises(WebSocketDisconnect) as info:
            while True:
                frame = ws.receive_json()
                assert frame.get("stream_sequence") != 3  # never a silent jump from 1 to 3
    assert info.value.code == 4003  # resync instead


def test_p10b_a_purge_between_subscribe_and_dispatch_closes_with_resync_required(
        world, monkeypatch: pytest.MonkeyPatch) -> None:
    import concord.realtime.endpoint as endpoint

    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    for body in ("one body", "two body"):
        send(a, "alice", channel, body)
    real = endpoint._subscribe

    def then_purge(*args):  # noqa: ANN002, ANN202
        result = real(*args)  # the cursor check passed; a purge commits before the dispatcher reads
        a.sql("DELETE FROM events WHERE stream_id = :c AND stream_sequence = 1", c=channel)
        return result

    monkeypatch.setattr(endpoint, "_subscribe", then_purge)
    with connect(a, "bob") as ws:
        ws.receive_json()
        assert subscribe(ws, "channel", channel, after=0)["type"] == "subscribed"
        with pytest.raises(WebSocketDisconnect) as info:
            while True:
                assert ws.receive_json()["type"] != "event"  # sequence 2 is never sent in place of 1
    assert info.value.code == 4003


def test_no_purge_while_a_restore_is_in_progress(world) -> None:
    from sqlalchemy import text

    from concord.db.engine import make_engine

    a, config = world
    channel = general(a, server_with(a, "bob"))
    send(a, "alice", channel, "kept during the restore")
    a.application.state.clock.advance(timedelta(days=7))
    migration = make_engine(config.settings.database, "migration")
    try:
        with migration.begin() as c:  # set by `concord restore` from another process (M4d)
            c.execute(text("UPDATE deployment_state SET restore_in_progress = true"))
        assert purge(a) is None
        assert a.sql("SELECT count(*) FROM events WHERE stream_id = :c", c=channel)[0][0] == 1
        with migration.begin() as c:
            c.execute(text("UPDATE deployment_state SET restore_in_progress = false"))
        assert purge(a).events >= 1
    finally:
        with migration.begin() as c:  # never leave the flag set for a later test, even on failure
            c.execute(text("UPDATE deployment_state SET restore_in_progress = false"))
        migration.dispose()


def test_a_failed_run_is_logged_by_type_only(caplog: pytest.LogCaptureFixture) -> None:
    class Broken:
        def begin(self):  # noqa: ANN202
            raise ConnectionError("postgresql://user:secret@db/concord")

    with caplog.at_level(logging.WARNING, logger="concord.retention"):
        retention.run_logged(Broken(), RetentionConfig(), None)  # type: ignore[arg-type]
    assert "ConnectionError" in caplog.text and "secret" not in caplog.text


def test_a_very_long_event_retention_purges_nothing_rather_than_failing(world) -> None:
    a, _ = world
    send(a, "alice", general(a, server_with(a, "bob")), "kept for ages")
    state = a.application.state
    purged = retention.run(state.engine, RetentionConfig(event_log_days=10**9), state.clock)
    assert purged is not None and purged.events == 0
