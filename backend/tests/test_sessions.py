"""`02` stage 5: session lifetime, sign-out, the session list, CSRF, and revocation (P13 to P15, P18 to P22, P44,
P48; T10 to T12, T17, T32, T36), and the later-request parts of T4, T6, T58, and T63."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.app import create_app
from concord.clock import FixedClock
from concord.config import RateLimitsConfig
from concord.ratelimit import RateLimits
from concord.security import CSRF_HEADER, csrf_token
from concord.sessions import COOKIE_NAME, describe_client, digest
from test_registration import ORIGIN, PASSWORD, START, do_setup

pytestmark = pytest.mark.db
API = "/api/v1"


@pytest.fixture
def ready(migrated):
    do_setup(migrated)
    application = create_app(migrated)
    with TestClient(application, base_url="https://chat.example.test") as client:
        application.state.clock = FixedClock(START)
        # Sign-in limits high enough for tests that open many sessions; T23 and T62 test the limits themselves.
        application.state.rate_limits = RateLimits(RateLimitsConfig(sign_in_per_source=1000,
                                                                    sign_in_per_username=1000), FixedClock(START))
        call(client, "post", "/registrations", json={"username": "alice", "password": PASSWORD},
             headers={"Origin": ORIGIN})
        yield application, client, migrated


def call(client: TestClient, method: str, path: str, *, cookie: str | None = None, token: str | None = None,
         **kw):  # noqa: ANN201
    """Sends exactly the given cookie and token, never what the client's jar holds."""
    headers = dict(kw.pop("headers", {}))
    headers["Cookie"] = f"{COOKIE_NAME}={cookie}" if cookie else ""
    if token:
        headers[CSRF_HEADER] = token
    client.cookies.clear()
    response = getattr(client, method)(API + path, headers=headers, **kw)
    client.cookies.clear()
    return response


def sign_in(client: TestClient, username: str = "alice") -> str:
    response = call(client, "post", "/sessions", json={"username": username, "password": PASSWORD},
                    headers={"Origin": ORIGIN, "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0"})
    assert response.status_code == 201
    return response.headers["set-cookie"].split(";")[0].split("=", 1)[1]


def read(client: TestClient, cookie: str):  # noqa: ANN201
    return call(client, "get", "/session", cookie=cookie)


def token_for(client: TestClient, cookie: str) -> str:
    return read(client, cookie).json()["csrf_token"]


def read_id(application, cookie: str) -> str:  # noqa: ANN001
    with application.state.engine.connect() as c:
        return c.execute(text("SELECT id FROM sessions WHERE credential_digest = :d"), {"d": digest(cookie)}).scalar()


def clock(application) -> FixedClock:  # noqa: ANN001
    return application.state.clock


# The later-request parts of T4 and T6
def test_t4_t6_the_issued_cookie_authenticates_a_later_request(ready) -> None:
    application, client, _ = ready
    cookie = sign_in(client)
    response = read(client, cookie)
    assert response.status_code == 200 and response.json()["account"]["username"] == "alice"
    body = response.json()
    assert set(body) == {"account", "csrf_token", "dm_notice_acknowledged", "password_change_required",
                         "release_version", "instance_administrator"}  # the last is UI-1's
    assert response.headers["cache-control"] == "no-store" and cookie not in response.text


def test_no_session_is_session_required(ready) -> None:
    _, client, _ = ready
    for cookie in (None, "not-a-real-credential"):
        response = call(client, "get", "/session", cookie=cookie)
        assert response.status_code == 401 and response.json()["domain_error"] == "SessionRequired"


# T11, AUTH-6, A25, A26
def test_t11_absolute_deadline_is_exact_and_never_extended(ready) -> None:
    application, client, _ = ready
    cookie = sign_in(client)
    for _ in range(4):  # every 6 days, inside the idle window
        clock(application).advance(timedelta(days=6))
        assert read(client, cookie).status_code == 200
    application.state.clock = FixedClock(START + timedelta(days=30) - timedelta(seconds=1))
    assert read(client, cookie).status_code == 200
    application.state.clock = FixedClock(START + timedelta(days=30))
    assert read(client, cookie).json()["domain_error"] == "SessionRequired"


def test_t11_idle_timeout_is_exact_and_reset_by_use(ready) -> None:
    application, client, _ = ready
    cookie = sign_in(client)
    clock(application).advance(timedelta(days=7) - timedelta(seconds=1))
    assert read(client, cookie).status_code == 200  # authenticated use resets the idle window
    clock(application).advance(timedelta(days=7) - timedelta(seconds=1))
    assert read(client, cookie).status_code == 200
    clock(application).advance(timedelta(days=7))
    assert read(client, cookie).status_code == 401
    with application.state.engine.connect() as c:  # the dead row was removed when presented (A14)
        assert c.execute(text("SELECT count(*) FROM sessions WHERE credential_digest = :d"),
                         {"d": digest(cookie)}).scalar_one() == 0


def test_a_deactivated_or_locked_account_has_no_usable_session(ready) -> None:
    application, client, _ = ready
    cookie = sign_in(client)
    for change in ("state = 'deactivated'", "restore_locked = true"):
        with application.state.engine.begin() as c:
            c.execute(text(f"UPDATE accounts SET {change} WHERE username = 'alice'"))
        assert read(client, cookie).status_code == 401
        with application.state.engine.begin() as c:
            c.execute(text("UPDATE accounts SET state = 'active', restore_locked = false WHERE username = 'alice'"))


# T10, T12, T17, T32, P13 to P15
def test_t10_sign_out_ends_only_the_current_session_and_repeats_harmlessly(ready) -> None:
    application, client, _ = ready
    here, elsewhere = sign_in(client), sign_in(client)
    response = call(client, "delete", "/session", cookie=here, token=token_for(client, here))
    assert response.status_code == 204 and response.headers["cache-control"] == "no-store"
    cleared = response.headers["set-cookie"]
    assert cleared.startswith(f"{COOKIE_NAME}=;") and "1970" in cleared and "Max-Age=0" in cleared
    for attribute in ("Path=/", "Secure", "HttpOnly", "SameSite=Lax"):
        assert attribute in cleared
    assert "Domain" not in cleared
    assert read(client, here).status_code == 401  # T12: refused on the next request, no cache delay
    assert read(client, elsewhere).status_code == 200
    again = call(client, "delete", "/session", cookie=here)  # dead session: no token needed, nothing changes
    assert again.status_code == 204 and "1970" in again.headers["set-cookie"]


def test_t17_state_changes_need_the_sessions_own_token(ready) -> None:
    application, client, _ = ready
    mine, other = sign_in(client), sign_in(client)
    for token in (None, "wrong", token_for(client, other)):
        response = call(client, "delete", "/session", cookie=mine, token=token)
        assert response.status_code == 403 and response.json()["domain_error"] == "CsrfTokenInvalid"
        assert read(client, mine).status_code == 200  # state unchanged
    assert call(client, "delete", "/session", cookie=mine, token=token_for(client, mine)).status_code == 204


# T36, P21, P48
def test_t36_the_token_is_derived_stable_across_tabs_and_stored_nowhere(ready) -> None:
    application, client, config = ready
    cookie = sign_in(client)
    with application.state.engine.connect() as c:
        session_id = c.execute(text("SELECT id FROM sessions WHERE credential_digest = :d"),
                               {"d": digest(cookie)}).scalar_one()
        dump = " ".join(str(v) for row in c.execute(text("SELECT * FROM sessions")).all() for v in row)
    tab1, tab2 = token_for(client, cookie), token_for(client, cookie)
    assert tab1 == tab2 == csrf_token(application.state.csrf_secret, session_id)
    assert tab1 not in dump
    other = sign_in(client, "alice")
    assert token_for(client, other) != tab1  # a new session row, a new token (sign-in rotation)
    # Two tabs on one session each make a state-changing request, in either order.
    spare1, spare2 = sign_in(client), sign_in(client)
    for tab_token, target in ((tab2, spare1), (tab1, spare2)):
        target_id = next(r["id"] for r in call(client, "get", "/account/sessions", cookie=cookie).json()["sessions"]
                         if r["id"] != session_id and read_id(application, target) == r["id"])
        assert call(client, "delete", f"/account/sessions/{target_id}", cookie=cookie,
                    token=tab_token).status_code == 204


def test_t36_a_rotated_secret_invalidates_old_tokens_after_restart(ready, tmp_path) -> None:
    application, client, config = ready
    cookie = sign_in(client)
    old = token_for(client, cookie)
    config.settings.secrets.csrf_secret.file.write_text("y" * 64)
    rotated = create_app(config)
    with TestClient(rotated, base_url="https://chat.example.test") as fresh:
        rotated.state.clock = FixedClock(START)
        refused = call(fresh, "delete", "/session", cookie=cookie, token=old)
        assert refused.status_code == 403
        new = token_for(fresh, cookie)
        assert new != old and call(fresh, "delete", "/session", cookie=cookie, token=new).status_code == 204


# P44, A6b, A6c
def test_p44_an_account_lists_and_ends_its_own_sessions(ready) -> None:
    application, client, _ = ready
    here, there = sign_in(client), sign_in(client)
    listing = call(client, "get", "/account/sessions", cookie=here).json()["sessions"]
    current = [s for s in listing if s["current"]]
    assert len(current) == 1 and all(s["client"] for s in listing)
    assert "Firefox on Linux" in {s["client"] for s in listing}
    text_body = str(listing)
    assert here not in text_body and there not in text_body
    target = read_id(application, there)
    assert call(client, "delete", f"/account/sessions/{target}", cookie=here,
                token=token_for(client, here)).status_code == 204
    assert len(call(client, "get", "/account/sessions", cookie=here).json()["sessions"]) == len(listing) - 1
    assert read(client, there).status_code == 401  # the ended session is refused on its next request (T12)


def test_p44_expired_sessions_are_neither_listed_nor_endable(ready) -> None:
    application, client, _ = ready
    stale = sign_in(client)
    stale_id = read_id(application, stale)
    clock(application).advance(timedelta(days=8))  # stale is idle-expired; nothing has presented it
    here = sign_in(client)
    with application.state.engine.begin() as c:  # put the stale row back as a long-running process would hold it
        c.execute(text("INSERT INTO sessions (id, instance, account_id, credential_digest, created_at,"
                       " absolute_deadline, last_used_at) SELECT :id, instance, account_id, :d, created_at,"
                       " absolute_deadline, created_at - interval '8 days' FROM sessions WHERE credential_digest = :h"),
                  {"id": stale_id, "d": digest(stale), "h": digest(here)})
    listing = call(client, "get", "/account/sessions", cookie=here).json()["sessions"]
    assert stale_id not in {s["id"] for s in listing}
    response = call(client, "delete", f"/account/sessions/{stale_id}", cookie=here, token=token_for(client, here))
    assert response.status_code == 404


def test_a_request_refused_for_its_token_is_not_use(ready) -> None:
    application, client, _ = ready
    cookie = sign_in(client)
    clock(application).advance(timedelta(days=6))
    call(client, "delete", "/session", cookie=cookie, token="forged")  # refused: must not reset the idle window
    clock(application).advance(timedelta(days=1))  # 7 days after the last real use
    assert read(client, cookie).status_code == 401


def test_a_refused_session_logs_its_cause_only(ready, caplog: pytest.LogCaptureFixture) -> None:
    application, client, _ = ready
    cookie = sign_in(client)
    with caplog.at_level("INFO", logger="concord.auth"):
        read(client, "no-such-session")
        clock(application).advance(timedelta(days=8))
        read(client, cookie)
    assert "cause=session_missing" in caplog.text and "cause=session_expired" in caplog.text
    assert cookie not in caplog.text and "no-such-session" not in caplog.text


def test_the_startup_sweep_removes_expired_sessions(ready) -> None:
    application, client, config = ready
    sign_in(client)
    restarted = create_app(config)
    restarted.state.clock = FixedClock(START + timedelta(days=31))  # every session is past its absolute deadline
    with TestClient(restarted, base_url="https://chat.example.test"):
        with restarted.state.engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM sessions")).scalar_one() == 0


def test_p44_another_accounts_session_is_not_found(ready) -> None:
    application, client, _ = ready
    call(client, "post", "/registrations", json={"username": "bob", "password": PASSWORD}, headers={"Origin": ORIGIN})
    bob = sign_in(client, "bob")
    alice = sign_in(client)
    with application.state.engine.connect() as c:
        bobs = c.execute(text("SELECT id FROM sessions WHERE credential_digest = :d"), {"d": digest(bob)}).scalar_one()
    for target in (bobs, "AAAAAAAAAAAAAAAAAAAAAA"):
        response = call(client, "delete", f"/account/sessions/{target}", cookie=alice, token=token_for(client, alice))
        assert response.status_code == 404 and response.json()["domain_error"] == "NotFound"
    assert read(client, bob).status_code == 200


# The later-request parts of T58 and T63
def test_t63_a_replaced_session_no_longer_authenticates(ready) -> None:
    _, client, _ = ready
    held = sign_in(client)
    replacement = call(client, "post", "/sessions", cookie=held, json={"username": "alice", "password": PASSWORD},
                       headers={"Origin": ORIGIN})
    new = replacement.headers["set-cookie"].split(";")[0].split("=", 1)[1]
    assert read(client, held).status_code == 401 and read(client, new).status_code == 200


def test_t58_the_newest_sessions_authenticate_at_the_cap(ready) -> None:
    application, client, _ = ready
    cookies = []
    for _ in range(11):  # successive creation times, so "oldest" is not a tie
        clock(application).advance(timedelta(seconds=1))
        cookies.append(sign_in(client))
    assert read(client, cookies[0]).status_code == 401  # the oldest was revoked
    assert all(read(client, c).status_code == 200 for c in cookies[1:])


def test_expired_sessions_do_not_count_toward_the_cap(ready) -> None:
    application, client, config = ready
    for _ in range(9):
        sign_in(client)
    clock(application).advance(timedelta(days=8))  # all of them are now idle-expired
    live = sign_in(client)
    with application.state.engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM sessions s JOIN accounts a ON a.id = s.account_id"
                              " WHERE a.username = 'alice'")).scalar_one() == 1
    assert read(client, live).status_code == 200


def test_coarse_client_descriptions() -> None:
    assert describe_client("Mozilla/5.0 (Windows NT 10.0) AppleWebKit Chrome/140.0 Safari/537.36 Edg/140.0") \
        == "Edge on Windows"
    assert describe_client("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Safari/604.1") == "Safari on iOS"
    assert describe_client(None) == "Unknown browser"
