"""`02` stage 4: sign-in and session issuance (P7 to P11, P17, P43, P45 to P47; T6 to T9, T58, T60, T61, T63)."""

from __future__ import annotations

import threading
from datetime import timedelta

import pytest
from argon2 import PasswordHasher, Type
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.app import create_app
from concord.clock import FixedClock
from concord.config import PasswordsConfig, RateLimitsConfig
from concord.errors import DomainError
from concord.ids import new_id
from concord.passwords import MAX_VERIFY_BYTES, PasswordHashing
from concord.ratelimit import RateLimits
from concord.sessions import COOKIE_NAME, digest, issue
from test_registration import ORIGIN, PASSWORD, START, do_setup

pytestmark = pytest.mark.db


@pytest.fixture
def ready(migrated):
    do_setup(migrated)
    application = create_app(migrated)
    with TestClient(application, base_url="https://chat.example.test") as client:
        application.state.clock = FixedClock(START)
        client.post("/api/v1/registrations", json={"username": "alice", "password": PASSWORD},
                    headers={"Origin": ORIGIN})
        client.cookies.clear()
        yield application, client


def sign_in(client: TestClient, username: str = "alice", password: str = PASSWORD, *, origin: str | None = ORIGIN,
            cookie: str | None = None):  # noqa: ANN201
    """Sends exactly the cookie given (none by default), never whatever the client's jar holds."""
    headers = {"Origin": origin} if origin else {}
    client.cookies.clear()
    if cookie:
        headers["Cookie"] = f"{COOKIE_NAME}={cookie}"
    response = client.post("/api/v1/sessions", json={"username": username, "password": password}, headers=headers)
    client.cookies.clear()
    return response


def credential(response) -> str:  # noqa: ANN001
    return response.headers["set-cookie"].split(";")[0].split("=", 1)[1]


def sql(application, statement: str, **params):  # noqa: ANN001, ANN201
    with application.state.engine.begin() as c:
        result = c.execute(text(statement), params)
        return result.all() if result.returns_rows else None


def live(application, value: str) -> bool:  # noqa: ANN001
    return bool(sql(application, "SELECT 1 FROM sessions WHERE credential_digest = :d", d=digest(value)))


def alice(application) -> str:  # noqa: ANN001
    return sql(application, "SELECT id FROM accounts WHERE username = 'alice'")[0][0]


class Counting:
    """Counts Argon2id calls by wrapping the pool's runner."""

    def __init__(self, hashing: PasswordHashing, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls = 0
        real = hashing._run

        def run(fn, *args):  # noqa: ANN001, ANN202
            self.calls += 1
            return real(fn, *args)

        monkeypatch.setattr(hashing, "_run", run)


# T6, P9, P11
def test_t6_sign_in_creates_a_usable_session(ready) -> None:
    application, client = ready
    response = sign_in(client, username="Alice")  # folded (P9)
    assert response.status_code == 201 and response.json()["account"]["username"] == "alice"
    cookie = response.headers["set-cookie"]
    for attribute in ("Path=/", "Secure", "HttpOnly", "SameSite=Lax", "Max-Age=2592000"):
        assert attribute in cookie
    assert len(response.headers.get_list("set-cookie")) == 1  # only the session credential (P11)
    assert response.headers["cache-control"] == "no-store" and PASSWORD not in response.text
    row = sql(application, "SELECT account_id, absolute_deadline FROM sessions WHERE credential_digest = :d",
              d=digest(credential(response)))
    assert row[0][0] == alice(application) and row[0][1] == START + timedelta(days=30)


# T7, T8, T9, P7
def test_t7_t8_t9_failures_are_identical_and_create_nothing(ready) -> None:
    application, client = ready
    before = sql(application, "SELECT count(*) FROM sessions")[0][0]
    wrong = sign_in(client, password="not the password at all")
    missing = sign_in(client, username="nobody", password="anything goes here")
    for response in (wrong, missing):
        assert response.status_code == 401 and "set-cookie" not in response.headers
    strip = [{k: v for k, v in r.json().items() if k != "request_id"} for r in (wrong, missing)]
    assert strip[0] == strip[1] and strip[0]["domain_error"] == "InvalidCredentials"
    assert sql(application, "SELECT count(*) FROM sessions")[0][0] == before


# T61, P8
@pytest.mark.parametrize("case", ["unknown", "locked", "deactivated", "deleted", "one_time", "spent", "wrong"])
def test_t61_every_refusal_costs_one_verification(ready, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    application, client = ready
    password = PASSWORD
    username = "alice"
    if case == "unknown":
        username = "nobody"
    elif case == "locked":
        sql(application, "UPDATE accounts SET restore_locked = true WHERE username = 'alice'")
    elif case in ("deactivated", "deleted"):
        sql(application, "UPDATE accounts SET state = :s WHERE username = 'alice'", s=case)
    elif case == "one_time":  # an expired operator one-time password
        sql(application, "UPDATE credentials SET one_time = true, expires_at = :t", t=START - timedelta(hours=1))
    elif case == "spent":  # an unexpired one already used for a sign-in
        sql(application, "UPDATE credentials SET one_time = true, one_time_spent = true, expires_at = :t",
            t=START + timedelta(hours=1))
    else:
        password = "a different long password"
    reference = sign_in(client, username="nobody-at-all", password="anything at all here")
    counter = Counting(application.state.hashing, monkeypatch)
    response = sign_in(client, username=username, password=password)
    assert response.status_code == 401 and response.json()["domain_error"] == "InvalidCredentials"
    assert counter.calls == 1

    def stripped(r) -> dict:  # noqa: ANN001
        return {k: v for k, v in r.json().items() if k != "request_id"}

    assert stripped(response) == stripped(reference)  # identical to an unknown username's refusal


# T60, P45
def test_t60_cheap_refusals_do_no_hashing(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client = ready
    counter = Counting(application.state.hashing, monkeypatch)
    assert sign_in(client, origin=None).json()["domain_error"] == "OriginNotApproved"
    assert sign_in(client, origin="https://evil.example").status_code == 403
    long = sign_in(client, password="é" * 256 + "x")  # 513 UTF-8 bytes after NFC
    assert len(("é" * 256 + "x").encode()) == MAX_VERIFY_BYTES + 1 and long.status_code == 401
    application.state.rate_limits = RateLimits(RateLimitsConfig(sign_in_per_source=1), application.state.clock)
    application.state.rate_limits.sign_in("testclient", "someone")
    limited = sign_in(client)
    assert limited.status_code == 429 and limited.json()["domain_error"] == "RateLimited"
    assert counter.calls == 0


def test_t60_a_busy_pool_refuses_after_the_wait() -> None:
    # The pool's wait is a real thread wait on a semaphore, so the test shortens it to 50 ms rather than injecting a
    # clock; the 10-second default is asserted separately.
    from concord.passwords import POOL_WAIT_SECONDS

    assert POOL_WAIT_SECONDS == 10.0
    hashing = PasswordHashing(PasswordsConfig(), pool_size=2, wait_seconds=0.05)
    release, started = threading.Event(), threading.Barrier(3)

    def hold() -> None:
        started.wait(5)
        release.wait(5)

    holders = [threading.Thread(target=hashing._run, args=(hold,)) for _ in range(2)]
    for t in holders:
        t.start()
    started.wait(5)
    try:
        with pytest.raises(DomainError) as info:
            hashing.verify(hashing._dummy, PASSWORD)
        assert info.value.domain_error == "PasswordHashingBusy"
    finally:
        release.set()
        for t in holders:
            t.join()
        hashing.close()


@pytest.mark.parametrize("override", [{"argon2_memory_kib": 1024 * 1024 + 1}, {"argon2_iterations": 11}])
def test_t60_argon2_ceilings_stop_startup(override: dict[str, int]) -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        PasswordsConfig(**override)


# P43
def test_p43_a_weaker_hash_is_rehashed_on_sign_in(ready) -> None:
    application, client = ready
    weak = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1, type=Type.ID).hash(PASSWORD)
    sql(application, "UPDATE credentials SET hash = :h WHERE account_id = :a", h=weak, a=alice(application))
    assert sign_in(client).status_code == 201
    stored = sql(application, "SELECT hash FROM credentials WHERE account_id = :a", a=alice(application))[0][0]
    assert stored.startswith("$argon2id$v=19$m=65536,t=3,p=1$")


def test_p43_a_stronger_hash_is_kept(ready) -> None:
    application, client = ready
    strong = PasswordHasher(time_cost=4, memory_cost=65536, parallelism=1, type=Type.ID).hash(PASSWORD)
    sql(application, "UPDATE credentials SET hash = :h WHERE account_id = :a", h=strong, a=alice(application))
    assert sign_in(client).status_code == 201
    assert sql(application, "SELECT hash FROM credentials WHERE account_id = :a", a=alice(application))[0][0] == strong


def test_p45_the_bound_is_measured_after_nfc(ready) -> None:
    import unicodedata

    application, client = ready
    nfc = "\uac00" * 100  # 100 Hangul syllables: 300 bytes as NFC, about 900 decomposed
    nfd = unicodedata.normalize("NFD", nfc)
    assert len(nfd.encode()) > MAX_VERIFY_BYTES
    stored = application.state.hashing.hash(nfc)
    sql(application, "UPDATE credentials SET hash = :h WHERE account_id = :a", h=stored, a=alice(application))
    assert sign_in(client, password=nfd).status_code == 201


def test_p46_a_change_committed_during_verification_wins(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client = ready
    account = alice(application)
    real = application.state.hashing.verify
    replacement = application.state.hashing.hash("a newer long password")

    def verify_then_change(stored: str, password: str) -> bool:
        ok = real(stored, password)
        sql(application, "UPDATE credentials SET hash = :h WHERE account_id = :a", h=replacement, a=account)
        return ok

    monkeypatch.setattr(application.state.hashing, "verify", verify_then_change)
    before = sql(application, "SELECT count(*) FROM sessions")[0][0]
    response = sign_in(client)
    assert response.status_code == 401 and response.json()["domain_error"] == "InvalidCredentials"
    assert sql(application, "SELECT count(*) FROM sessions")[0][0] == before


def test_p46_a_deactivation_committed_during_verification_wins(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client = ready
    real = application.state.hashing.verify

    def verify_then_deactivate(stored: str, password: str) -> bool:
        ok = real(stored, password)
        sql(application, "UPDATE accounts SET state = 'deactivated' WHERE username = 'alice'")
        return ok

    monkeypatch.setattr(application.state.hashing, "verify", verify_then_deactivate)
    before = sql(application, "SELECT count(*) FROM sessions")[0][0]
    response = sign_in(client)
    assert response.status_code == 401 and response.json()["domain_error"] == "InvalidCredentials"
    assert sql(application, "SELECT count(*) FROM sessions")[0][0] == before


def test_p43_policy_is_never_checked_at_sign_in(ready) -> None:
    application, client = ready
    common = PasswordHasher(type=Type.ID).hash("1qaz2wsx3edc")  # in the list, but set before the list existed
    sql(application, "UPDATE credentials SET hash = :h WHERE account_id = :a", h=common, a=alice(application))
    assert sign_in(client, password="1qaz2wsx3edc").status_code == 201


# T63, P47
def test_t63_signing_in_while_holding_a_session_replaces_it(ready) -> None:
    application, client = ready
    held = credential(sign_in(client))
    failed = sign_in(client, password="a wrong long password", cookie=held)
    assert failed.status_code == 401 and live(application, held)  # a failure leaves it untouched
    same = sign_in(client, cookie=held)  # the same account
    assert same.status_code == 201 and not live(application, held) and live(application, credential(same))
    held = credential(same)
    client.cookies.clear()
    client.post("/api/v1/registrations", json={"username": "bob", "password": PASSWORD}, headers={"Origin": ORIGIN})
    client.cookies.clear()
    assert live(application, held)  # registering bob sent no cookie, so it ended nothing
    replaced = sign_in(client, username="bob", cookie=held)  # another account
    assert replaced.status_code == 201 and not live(application, held) and live(application, credential(replaced))


# T58, P11
def test_t58_concurrent_sign_ins_at_the_cap_stay_within_it(ready) -> None:
    application, client = ready
    account = alice(application)
    sql(application, "DELETE FROM sessions")
    with application.state.engine.begin() as c:
        for i in range(10):
            issue(c, account, "chat.example.test", FixedClock(START), now=START + timedelta(minutes=i))
    earliest = [r[0] for r in sql(application, "SELECT id FROM sessions ORDER BY created_at LIMIT 3")]
    application.state.clock = FixedClock(START + timedelta(hours=1))
    results: list = []

    def one() -> None:  # each request sends no cookie, so no sign-in replaces another's new session
        results.append(client.post("/api/v1/sessions", json={"username": "alice", "password": PASSWORD},
                                   headers={"Origin": ORIGIN, "Cookie": ""}))

    threads = [threading.Thread(target=one) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert [r.status_code for r in results] == [201, 201, 201]
    remaining = {r[0] for r in sql(application, "SELECT id FROM sessions WHERE account_id = :a", a=account)}
    assert len(remaining) == 10 and not remaining & set(earliest)
    assert all(live(application, credential(r)) for r in results)


def test_t58_equal_creation_times_revoke_the_lower_identifier(ready) -> None:
    application, client = ready
    account = alice(application)
    sql(application, "DELETE FROM sessions")
    ids = sorted(new_id() for _ in range(10))
    for i, sid in enumerate(ids):
        sql(application, "INSERT INTO sessions (id, instance, account_id, credential_digest, created_at,"
                         " absolute_deadline, last_used_at) VALUES (:id, 'chat.example.test', :a, :d, :t, :t2, :t)",
            id=sid, a=account, d=digest(f"c{i}"), t=START, t2=START + timedelta(days=30))
    assert sign_in(client).status_code == 201
    remaining = {r[0] for r in sql(application, "SELECT id FROM sessions")}
    assert ids[0] not in remaining and all(i in remaining for i in ids[1:])


# P17
def test_p17_a_session_is_scoped_to_its_instance_and_account(ready) -> None:
    application, client = ready
    value = credential(sign_in(client))
    row = sql(application, "SELECT instance, account_id FROM sessions WHERE credential_digest = :d", d=digest(value))
    assert tuple(row[0]) == ("chat.example.test", alice(application))


def test_the_sign_in_log_names_no_unknown_username(ready, caplog: pytest.LogCaptureFixture) -> None:
    _, client = ready
    with caplog.at_level("INFO", logger="concord.auth"):
        sign_in(client, username="hunter2hunter2", password="anything at all")
    assert "event=sign_in_failed account=-" in caplog.text and "hunter2" not in caplog.text

