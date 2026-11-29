"""`04` stages 3, 4, and 7 with `02` stage 6: the dispatcher, replay, delivery-time authorization, and WebSocket
authentication (`04` T13, T14, T15, T19, T24, T34, T37, T40's channel-creation and private-channel cases; `02` T11's
idle window, T15, T29, T63's closure, WS-1, WS-2, WS-5, WS-8; `05` P22 to P28). The 30-second revalidation is forced
with ``revalidate_now``. T22 and T32 are client behaviour (`07`); T41's per-step recipients query and the rest of
T40 are listed in the `04` stage 7 note as still to come."""

from __future__ import annotations

from datetime import timedelta

import pytest
from starlette.websockets import WebSocketDisconnect

from test_memberships import server_with
from test_messages import ack, dm, general, send
from test_servers_channels import Actors, world  # noqa: F401

pytestmark = pytest.mark.db
ORIGIN = "https://chat.example.test"


def connect(a: Actors, who: str | None, origin: str | None = ORIGIN):  # noqa: ANN201
    headers = {}
    if origin:
        headers["Origin"] = origin
    if who:
        headers["Cookie"] = f"__Host-concord_session={a.cookies[who]}"
    return a.client.websocket_connect("/api/v1/events", headers=headers)


def subscribe(ws, kind: str, stream: str, after: int | None = None) -> dict:  # noqa: ANN001
    ws.send_json({"type": "subscribe", "stream": {"kind": kind, "id": stream}, "after": after})
    return ws.receive_json()


def next_event(ws) -> dict:  # noqa: ANN001
    while True:
        frame = ws.receive_json()
        if frame["type"] in ("event", "stream_ended"):
            return frame


# Handshake (WS-1, WS-2, WS-5, P23; `02` T15, T29)
def refused(a: Actors, headers: dict[str, str]) -> int:
    with pytest.raises(WebSocketDisconnect) as info, a.client.websocket_connect("/api/v1/events", headers=headers):
        pass
    return info.value.code


@pytest.mark.parametrize("case", ["no_session", "invalid", "expired", "revoked"])
def test_t15_a_handshake_without_a_live_session_never_upgrades(world, case: str) -> None:
    from test_sessions import read_id

    a, _ = world
    cookie = "not-a-credential" if case == "invalid" else (None if case == "no_session" else a.cookies["bob"])
    if case == "expired":
        a.application.state.clock.advance(timedelta(days=8))
    if case == "revoked":
        a.sql("DELETE FROM sessions WHERE id = :s", s=read_id(a.application, cookie))
    headers = {"Origin": ORIGIN} | ({"Cookie": f"__Host-concord_session={cookie}"} if cookie else {})
    assert refused(a, headers) == 1008


@pytest.mark.parametrize("origin", [None, "", "null", "https://evil.example", "http://chat.example.test",
                                    "https://chat.example.test:8443", "https://chat.example.test.evil",
                                    "https://chat.example.test/", "not a url"])
def test_t29_an_unapproved_or_malformed_origin_never_upgrades(world, origin: str | None) -> None:
    a, _ = world
    headers = {"Cookie": f"__Host-concord_session={a.cookies['bob']}"} | ({} if origin is None else {"Origin": origin})
    assert refused(a, headers) == 1008


def test_t29_an_origin_matching_only_the_host_header_is_refused(world) -> None:
    a, _ = world
    headers = {"Cookie": f"__Host-concord_session={a.cookies['bob']}", "Origin": "https://other.example",
               "Host": "other.example"}
    assert refused(a, headers) == 1008  # the approved list decides, never the request's own Host


def test_a_restricted_session_cannot_handshake(world) -> None:
    from test_reset import reset

    a, config = world
    one_time = reset(a.application, config, "bob")
    signed = a.client.post("/api/v1/sessions", json={"username": "bob", "password": one_time},
                           headers={"Origin": ORIGIN})
    a.cookies["bob"] = signed.headers["set-cookie"].split(";")[0].split("=", 1)[1]
    with pytest.raises(WebSocketDisconnect) as info, connect(a, "bob"):
        pass
    assert info.value.code == 1008


def test_the_handshake_is_authenticated_use(world) -> None:
    from test_sessions import read_id

    a, _ = world
    session = read_id(a.application, a.cookies["bob"])
    a.application.state.clock.advance(timedelta(days=3))
    with connect(a, "bob") as ws:
        ws.receive_json()
    used = a.sql("SELECT last_used_at FROM sessions WHERE id = :s", s=session)[0][0]
    assert used == a.application.state.clock.now()  # A26


def test_hello_and_live_delivery_in_counter_order(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    with connect(a, "bob") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello" and hello["protocol"] == 1 and "release_version" in hello
        assert subscribe(ws, "channel", channel)["type"] == "subscribed"
        for body in ("one", "two"):
            send(a, "alice", channel, body)
        first, second = next_event(ws), next_event(ws)
    assert [first["stream_sequence"], second["stream_sequence"]] == [1, 2]
    assert first["event_type"] == "message.created" and "one" not in str(first)  # no body (RT-4)


def test_t13_a_private_channel_non_member_cannot_subscribe(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    secret = a.do("alice", "post", f"/servers/{server}/channels", json={"name": "s", "private": True}).json()["id"]
    with connect(a, "carol") as ws:
        ws.receive_json()
        refused = subscribe(ws, "channel", secret)
    assert refused["type"] == "subscribe_refused" and refused["domain_error"] == "NotFound"


def test_t14_t37_lost_access_ends_only_that_stream(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    secret = a.do("alice", "post", f"/servers/{server}/channels", json={"name": "s", "private": True}).json()["id"]
    a.do("alice", "post", f"/channels/{secret}/access/{a.id('bob')}")
    channel = general(a, server)
    with connect(a, "bob") as ws:
        ws.receive_json()
        subscribe(ws, "channel", secret)
        subscribe(ws, "channel", channel)
        a.do("alice", "delete", f"/channels/{secret}/access/{a.id('bob')}")
        ended = next_event(ws)  # before any further event on that channel (P18)
        assert ended == {"type": "stream_ended", "stream": {"kind": "channel", "id": secret}}
        send(a, "alice", channel, "still open")
        assert next_event(ws)["stream_id"] == channel  # the connection stays open (RT-6, WS-9)
        assert subscribe(ws, "channel", secret)["type"] == "subscribe_refused"  # and is refused at re-subscribe


def long_waits_only(a: Actors, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Make the safety net 60 s and wait, without sleeping, until the dispatcher is in such a wait; from then on only
    a ``notify`` wakes it. Returns a list that records each later ``notify``."""
    import concord.realtime.hub as hub_module

    hub = a.application.state.hub
    monkeypatch.setattr(hub_module, "SAFETY_NET_SECONDS", 60.0)
    with hub.waited:
        entered = hub.waits
        hub.notify()  # end the short wait in progress
        assert hub.waited.wait_for(lambda: hub.waits > entered, timeout=10)
    calls: list[int] = []
    real = hub.notify
    monkeypatch.setattr(hub, "notify", lambda: calls.append(1) or real())
    return calls


@pytest.mark.parametrize("how", ["sign_out", "own_session_end", "administrator_end", "eleventh_sign_in",
                                 "replacing_sign_in"])
def test_t15_t63_an_ended_session_closes_its_socket_without_waiting(world, how: str,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    from test_sessions import read_id, sign_in

    a, _ = world
    channel = general(a, server_with(a, "bob"))
    with connect(a, "bob") as ws:
        ws.receive_json()
        assert subscribe(ws, "channel", channel)["type"] == "subscribed"  # `04` T15: at least two streams
        assert subscribe(ws, "account", a.id("bob"))["type"] == "subscribed"
        if how == "own_session_end":
            a.cookies["bob-other"] = sign_in(a.client, "bob")  # before the wake-ups are counted: it notifies too
        calls = long_waits_only(a, monkeypatch)
        if how == "sign_out":
            assert a.do("bob", "delete", "/session").status_code == 204
        elif how == "own_session_end":  # P44, from another of the account's sessions
            mine = read_id(a.application, a.cookies["bob"])
            assert a.do("bob-other", "delete", f"/account/sessions/{mine}").status_code == 204
        elif how == "administrator_end":
            assert a.do("opsadmin", "delete", f"/accounts/{a.id('bob')}/sessions").status_code == 204
        elif how == "replacing_sign_in":  # `02` T63: signing in while holding the session replaces it (P47)
            assert presenting_sign_in(a, "bob", "a long and unusual passphrase").status_code == 201
        else:  # the 11th session revokes the oldest (A6a)
            for _ in range(10):
                a.application.state.clock.advance(timedelta(seconds=1))
                sign_in(a.client, "bob")
        assert calls  # the ending commit woke the dispatcher; the 60 s safety net cannot have closed it
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
    assert info.value.code == 4001


def presenting_sign_in(a: Actors, who: str, password: str):  # noqa: ANN201
    return a.client.post("/api/v1/sessions", json={"username": who, "password": password},
                         headers={"Origin": ORIGIN, "Cookie": f"__Host-concord_session={a.cookies[who]}"})


def test_t63_a_failed_sign_in_leaves_the_held_session_and_its_socket(world) -> None:
    a, _ = world
    channel = general(a, server_with(a, "bob"))
    with connect(a, "bob") as ws:
        ws.receive_json()
        subscribe(ws, "channel", channel)
        assert presenting_sign_in(a, "bob", "not the right passphrase").status_code == 401
        send(a, "alice", channel, "after the failed sign in")
        assert next_event(ws)["stream_id"] == channel  # still open and delivering
    assert a.do("bob", "get", "/session").status_code == 200


def test_t34_a_session_ended_without_a_notification_still_closes(world, monkeypatch: pytest.MonkeyPatch) -> None:
    """T34's suppressed-notification case. The 30-second schedule runs on the event loop's clock, not the injected
    one, so the per-tick session check (which catches an ended session whoever ended it) stands in for it here."""
    from test_sessions import read_id

    a, _ = world
    monkeypatch.setattr(a.application.state.hub, "notify", lambda: None)  # the closure path misses it
    with connect(a, "bob") as ws:
        ws.receive_json()
        a.sql("DELETE FROM sessions WHERE id = :s", s=read_id(a.application, a.cookies["bob"]))
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
    assert info.value.code == 4001


def test_t11_delivery_and_revalidation_do_not_reset_the_idle_window(world) -> None:
    from test_sessions import read_id

    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    session = read_id(a.application, a.cookies["bob"])
    with connect(a, "bob") as ws:
        ws.receive_json()
        handshake = a.application.state.clock.now()
        subscribe(ws, "channel", channel)
        a.application.state.clock.advance(timedelta(days=1))
        send(a, "alice", channel, "first body")
        next_event(ws)
        a.application.state.hub.revalidate_now()
        send(a, "alice", channel, "second body")
        next_event(ws)  # the forced revalidation ran in the tick that delivered this
    assert a.sql("SELECT last_used_at FROM sessions WHERE id = :s", s=session)[0][0] == handshake


def test_a_password_change_closes_with_session_renewed(world) -> None:
    a, _ = world
    with connect(a, "bob") as ws:
        ws.receive_json()
        changed = a.do("bob", "post", "/account/password", json={"current_password": "a long and unusual passphrase",
                                                                 "new_password": "a brand new long passphrase"})
        assert changed.status_code == 204
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
    assert info.value.code == 4002


def test_an_expired_session_is_closed_by_revalidation(world) -> None:
    a, _ = world
    with connect(a, "bob") as ws:
        ws.receive_json()
        a.application.state.clock.advance(timedelta(days=8))  # T34's expiry case; see the `04` stage 7 note
        a.application.state.hub.revalidate_now()
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
    assert info.value.code == 4001  # the revoked-session code (A23a)


def test_replay_from_a_cursor_and_unusable_cursors(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    for body in ("one", "two", "three"):
        send(a, "alice", channel, body)
    with connect(a, "bob") as ws:
        ws.receive_json()
        assert subscribe(ws, "channel", channel, after=1)["head"] == 3
        replayed = [next_event(ws)["stream_sequence"] for _ in range(2)]
    assert replayed == [2, 3]
    with connect(a, "bob") as ws:
        ws.receive_json()
        ahead = subscribe(ws, "channel", channel, after=9)  # ahead of the stream (P19)
        assert ahead["type"] == "replay_unavailable" and ahead["domain_error"] == "ReplayUnavailable"
    a.sql("DELETE FROM events WHERE stream_id = :c AND stream_sequence = 1", c=channel)  # purged by retention
    with connect(a, "bob") as ws:
        ws.receive_json()
        assert subscribe(ws, "channel", channel, after=0)["type"] == "replay_unavailable"


def test_t24_t43_dm_events_reach_participants_only(world) -> None:
    a, _ = world
    server_with(a, "bob")
    conversation = dm(a, "bob", "carol").json()["id"]
    ack(a, "bob")
    with connect(a, "opsadmin") as outsider:
        outsider.receive_json()
        assert subscribe(outsider, "conversation", conversation)["type"] == "subscribe_refused"  # M5d
        assert subscribe(outsider, "account", a.id("bob"))["type"] == "subscribe_refused"
    with connect(a, "carol") as ws:
        ws.receive_json()
        subscribe(ws, "conversation", conversation)
        a.do("bob", "post", f"/conversations/{conversation}/messages", json={"body": "hi"})
        assert next_event(ws)["stream_id"] == conversation


def test_t40_control_events_reach_only_those_who_may_see_their_subject(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")
    with connect(a, "carol") as ws:
        ws.receive_json()
        subscribe(ws, "server", server)
        a.do("alice", "post", f"/servers/{server}/channels", json={"name": "hidden", "private": True})
        a.do("alice", "post", f"/servers/{server}/channels", json={"name": "open"})
        event = next_event(ws)
    assert event["event_type"] == "channel.created" and event["payload"] == {"private": False}


def test_t19_an_overflowing_queue_closes_with_resync_required(world, monkeypatch: pytest.MonkeyPatch) -> None:
    import concord.realtime.hub as hub_module

    a, _ = world
    server = server_with(a, "bob", "carol")
    channel = general(a, server)
    monkeypatch.setattr(hub_module, "QUEUE_SIZE", 2)
    with connect(a, "bob") as ws, connect(a, "carol") as other:
        ws.receive_json()
        other.receive_json()
        subscribe(ws, "channel", channel)
        subscribe(other, "channel", channel)
        hub = a.application.state.hub
        stalled = next(c for c in hub.connections if c.account_id == a.id("bob"))
        stalled.ready.set = lambda: None  # the consumer stalls: nothing is taken off the queue
        received = []
        for body in ("first body", "second body", "third body", "fourth body"):
            send(a, "alice", channel, body)
            received.append(next_event(other)["stream_sequence"])  # other connections keep receiving
        assert received == [1, 2, 3, 4]
        assert len(stalled.pending) <= 2  # the stalled queue never grew past its bound
        with pytest.raises(WebSocketDisconnect) as info:
            while True:
                ws.receive_json()
    assert info.value.code == 4003


def test_unknown_client_frames_are_ignored(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    channel = general(a, server)
    with connect(a, "bob") as ws:
        ws.receive_json()
        ws.send_text("not json")
        ws.send_json({"type": "write", "stream": {"kind": "channel", "id": channel}})
        assert subscribe(ws, "channel", channel)["type"] == "subscribed"


def test_p18_a_deleted_channel_and_a_removal_end_their_streams(world) -> None:
    a, _ = world
    server = server_with(a, "bob")
    doomed = a.do("alice", "post", f"/servers/{server}/channels", json={"name": "doomed"}).json()["id"]
    with connect(a, "bob") as ws:
        ws.receive_json()
        subscribe(ws, "channel", doomed)
        subscribe(ws, "server", server)
        a.do("alice", "delete", f"/channels/{doomed}")
        frames = [ws.receive_json() for _ in range(2)]
        assert {"type": "stream_ended", "stream": {"kind": "channel", "id": doomed}} in frames
        a.do("alice", "delete", f"/servers/{server}/members/{a.id('bob')}")
        frame = ws.receive_json()
        while frame.get("type") == "event":
            assert frame["event_type"] != "membership.removed"  # learnt only through stream_ended (P16)
            frame = ws.receive_json()
        assert frame == {"type": "stream_ended", "stream": {"kind": "server", "id": server}}


def test_a_password_change_closes_other_sessions_as_ended(world) -> None:
    from test_sessions import sign_in

    a, _ = world
    other = sign_in(a.client, "bob")
    a.cookies["bob-other"] = other
    with connect(a, "bob-other") as ws:
        ws.receive_json()
        a.do("bob", "post", "/account/password", json={"current_password": "a long and unusual passphrase",
                                                     "new_password": "a brand new long passphrase"})
        with pytest.raises(WebSocketDisconnect) as info:
            ws.receive_json()
    assert info.value.code == 4001
