"""`02` stage 8: the known-password change (P23, P46, P48; T22, T56, T57, T59)."""

from __future__ import annotations

import threading
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.app import create_app
from concord.clock import FixedClock
from concord.config import RateLimitsConfig
from concord.ledger.storage import FileLedgerStorage, LedgerStorageError
from concord.ratelimit import RateLimits
from test_registration import ORIGIN, PASSWORD, START, do_setup
from test_sessions import call, read, read_id, sign_in, token_for

pytestmark = pytest.mark.db
NEW = "an entirely new long passphrase"


@pytest.fixture
def ready(migrated):
    do_setup(migrated)
    application = create_app(migrated)
    with TestClient(application, base_url="https://chat.example.test") as client:
        application.state.clock = FixedClock(START)
        application.state.rate_limits = RateLimits(RateLimitsConfig(sign_in_per_source=1000,
                                                                    sign_in_per_username=1000), FixedClock(START))
        call(client, "post", "/registrations", json={"username": "alice", "password": PASSWORD},
             headers={"Origin": ORIGIN})
        yield application, client, migrated


def change(client: TestClient, cookie: str, current: str = PASSWORD, new: str = NEW, token: str | None = None):  # noqa: ANN201
    return call(client, "post", "/account/password", cookie=cookie, token=token or token_for(client, cookie),
                json={"current_password": current, "new_password": new})


def signs_in(client: TestClient, password: str) -> bool:
    response = call(client, "post", "/sessions", json={"username": "alice", "password": password},
                    headers={"Origin": ORIGIN})
    return response.status_code == 201


def ledger(config) -> list[tuple[str | None, dict]]:  # noqa: ANN001
    return [(e.action, e.targets) for e in FileLedgerStorage(config.settings.ledger.path).entries()
            if e.kind == "action"]


def q(application, sql: str, **params):  # noqa: ANN001, ANN201
    with application.state.engine.connect() as c:
        return c.execute(text(sql), params).all()


def new_cookie(response) -> str:  # noqa: ANN001
    return response.headers["set-cookie"].split(";")[0].split("=", 1)[1]


# T22, P23, P48
def test_t22_a_change_disables_the_old_password_and_revokes_other_sessions(ready) -> None:
    application, client, config = ready
    mine, other1, other2 = sign_in(client), sign_in(client), sign_in(client)
    old_token = token_for(client, mine)
    deadline = q(application, "SELECT absolute_deadline FROM sessions WHERE id = :s", s=read_id(application, mine))[0][0]
    application.state.clock.advance(timedelta(days=3))
    response = change(client, mine)
    assert response.status_code == 204 and response.headers["cache-control"] == "no-store"
    renewed = new_cookie(response)
    cookie = response.headers["set-cookie"]
    for attribute in ("Path=/", "Secure", "HttpOnly", "SameSite=Lax"):
        assert attribute in cookie
    row = q(application, "SELECT absolute_deadline, last_used_at FROM sessions WHERE id = :s",
            s=read_id(application, renewed))[0]
    assert row.absolute_deadline == deadline and row.last_used_at == START + timedelta(days=3)  # A15c, P48
    assert f"Max-Age={int((deadline - (START + timedelta(days=3))).total_seconds())}" in cookie
    assert read(client, mine).status_code == 401  # the replaced row is gone
    assert read(client, other1).status_code == 401 and read(client, other2).status_code == 401
    assert read(client, renewed).status_code == 200 and token_for(client, renewed) != old_token
    assert not signs_in(client, PASSWORD) and signs_in(client, NEW)
    account = q(application, "SELECT id FROM accounts WHERE username = 'alice'")[0][0]
    assert ledger(config)[-1] == ("password_change", {"account": account})
    audit = q(application, "SELECT actor_id, target_id, outcome FROM audit_records WHERE action = 'own_password_change'")
    assert [tuple(r) for r in audit] == [(account, account, "succeeded")]
    stored = q(application, "SELECT hash FROM credentials WHERE account_id = :a", a=account)[0][0]
    assert stored not in str(FileLedgerStorage(config.settings.ledger.path).segment_entries(START.date().isoformat()))


def test_t22_a_wrong_current_password_changes_nothing(ready) -> None:
    application, client, config = ready
    mine, other = sign_in(client), sign_in(client)
    before = ledger(config)
    response = change(client, mine, current="not my current password")
    assert response.status_code == 403 and response.json()["domain_error"] == "CurrentPasswordIncorrect"
    assert read(client, mine).status_code == 200 and read(client, other).status_code == 200
    assert signs_in(client, PASSWORD) and ledger(config) == before


def test_the_change_needs_its_token_and_applies_the_policy(ready) -> None:
    _, client, _ = ready
    mine = sign_in(client)
    forged = call(client, "post", "/account/password", cookie=mine, token="forged",
                  json={"current_password": PASSWORD, "new_password": NEW})
    assert forged.status_code == 403 and forged.json()["domain_error"] == "CsrfTokenInvalid"
    for new, error in (("short", "PasswordTooShort"), ("1qaz2wsx3edc", "PasswordTooCommon")):
        response = change(client, mine, new=new)
        assert response.status_code == 422 and response.json()["domain_error"] == error
    assert signs_in(client, PASSWORD)


# T56
def test_t56_a_ledger_failure_fails_the_change(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, config = ready
    mine, other = sign_in(client), sign_in(client)

    def refuse(entry) -> None:  # noqa: ANN001
        raise LedgerStorageError("refused")

    monkeypatch.setattr(application.state.ledger_writer.storage, "append", refuse)
    response = change(client, mine)
    assert response.status_code == 503 and response.json()["domain_error"] == "DeletionLedgerUnavailable"
    monkeypatch.undo()
    assert signs_in(client, PASSWORD) and not signs_in(client, NEW)
    assert read(client, mine).status_code == 200 and read(client, other).status_code == 200
    assert not q(application, "SELECT 1 FROM audit_records WHERE action = 'own_password_change'")


def test_t56_the_entry_is_appended_after_every_check_and_before_commit(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, _ = ready
    mine = sign_in(client)
    order: list[str] = []
    writer = application.state.ledger_writer
    real_append = writer.storage.append

    def recording_append(entry) -> None:  # noqa: ANN001
        if entry.kind == "action":
            # The change is not yet visible to another connection: it has not committed.
            order.append("append:" + ("committed" if signs_in(client, NEW) else "uncommitted"))
        real_append(entry)

    monkeypatch.setattr(writer.storage, "append", recording_append)
    assert change(client, mine).status_code == 204
    assert order == ["append:uncommitted"] and signs_in(client, NEW)


# T57, P46
def test_t57_concurrent_changes_are_serialized(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, _ = ready
    first, second = sign_in(client), sign_in(client)
    tokens = {first: token_for(client, first), second: token_for(client, second)}
    barrier = threading.Barrier(2)
    real_hash = application.state.hashing.hash

    def hash_then_wait(password: str) -> str:
        value = real_hash(password)
        barrier.wait(10)  # both have verified the old password; now both race for the account lock
        return value

    monkeypatch.setattr(application.state.hashing, "hash", hash_then_wait)
    results: dict[str, int] = {}

    def run(cookie: str, new: str) -> None:
        response = client.post("/api/v1/account/password", json={"current_password": PASSWORD, "new_password": new},
                               headers={"Cookie": f"__Host-concord_session={cookie}", "X-CSRF-Token": tokens[cookie]})
        results[new] = response.status_code

    a, b = "the first brand new passphrase", "the second brand new passphrase"
    threads = [threading.Thread(target=run, args=(first, a)), threading.Thread(target=run, args=(second, b))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    monkeypatch.undo()
    assert sorted(results.values()) == [204, 403]  # the loser: CurrentPasswordIncorrect, re-verified under the lock
    winner = next(p for p, s in results.items() if s == 204)
    loser = a if winner == b else b
    assert signs_in(client, winner) and not signs_in(client, loser) and not signs_in(client, PASSWORD)


def test_t57_a_session_from_an_earlier_sign_in_is_revoked_by_the_change(ready) -> None:
    """The other T57 branch, a sign-in that verified the old password but takes the lock after the change, is
    refused by sign-in's re-check under the lock (`test_signin.py::test_p46_a_change_committed_during_verification_wins`)."""
    application, client, _ = ready
    mine = sign_in(client)
    raced = sign_in(client)  # a sign-in with the old password that committed before the change
    assert change(client, mine).status_code == 204
    assert read(client, raced).status_code == 401


# T59
def test_t59_re_entry_counts_against_the_sign_in_username_limit(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, _ = ready
    mine = sign_in(client)
    application.state.rate_limits = RateLimits(RateLimitsConfig(sign_in_per_username=3, sign_in_per_source=1000),
                                               application.state.clock)
    token = token_for(client, mine)
    for _ in range(3):
        assert change(client, mine, current="a wrong current password", token=token).status_code == 403
    calls: list[int] = []
    real = application.state.hashing._run
    monkeypatch.setattr(application.state.hashing, "_run", lambda fn, *a: calls.append(1) or real(fn, *a))
    fourth = change(client, mine, current="a wrong current password", token=token)
    assert fourth.status_code == 429 and fourth.json()["domain_error"] == "RateLimited"
    assert call(client, "post", "/sessions", json={"username": "alice", "password": PASSWORD},
                headers={"Origin": ORIGIN}).status_code == 429
    assert calls == []
    application.state.clock.advance(timedelta(minutes=15))
    assert change(client, mine, current="a wrong current password", token=token).status_code == 403
    assert signs_in(client, PASSWORD)  # an ordinary sign-in is admitted again too


def test_a_session_ended_during_the_change_refuses_it(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, _ = ready
    mine = sign_in(client)
    real = application.state.hashing.hash

    def hash_then_sign_out(password: str) -> str:
        value = real(password)
        with application.state.engine.begin() as c:  # the user signs this session out elsewhere meanwhile
            c.execute(text("DELETE FROM sessions WHERE id = :s"), {"s": read_id(application, mine)})
        return value

    token = token_for(client, mine)
    monkeypatch.setattr(application.state.hashing, "hash", hash_then_sign_out)
    response = change(client, mine, token=token)
    assert response.status_code == 401 and response.json()["domain_error"] == "SessionRequired"
    monkeypatch.undo()
    assert signs_in(client, PASSWORD) and not signs_in(client, NEW)


def test_a_deactivation_during_the_change_refuses_it(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, _ = ready
    mine = sign_in(client)
    real = application.state.hashing.hash

    def hash_then_deactivate(password: str) -> str:
        value = real(password)
        with application.state.engine.begin() as c:
            c.execute(text("UPDATE accounts SET state = 'deactivated' WHERE username = 'alice'"))
        return value

    token = token_for(client, mine)
    monkeypatch.setattr(application.state.hashing, "hash", hash_then_deactivate)
    assert change(client, mine, token=token).status_code == 401
    with application.state.engine.connect() as c:
        stored = c.execute(text("SELECT hash FROM credentials c JOIN accounts a ON a.id = c.account_id"
                                " WHERE a.username = 'alice'")).scalar_one()
    assert application.state.hashing.verify(stored, PASSWORD)  # unchanged
