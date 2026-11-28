"""`02` stage 3: registration (P1, P3 to P6, P45; T1 to T5, T27, T41; T23's registration half)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.app import create_app
from concord.clock import FixedClock
from concord.commonpasswords import entries, is_common
from concord.db.engine import make_engine
from concord.ledger import make_writer
from concord.config import RateLimitsConfig
from concord.passwords import PasswordHashing
from concord.ratelimit import RateLimits
from concord.sessions import COOKIE_NAME, digest
from concord.setup import run_setup

pytestmark = pytest.mark.db

ORIGIN = "https://chat.example.test"
PASSWORD = "a long and unusual passphrase"
START = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


def do_setup(config) -> None:  # noqa: ANN001
    engine = make_engine(config.settings.database, "migration")
    hashing = PasswordHashing(config.settings.passwords)
    clock = FixedClock(START)
    try:
        run_setup(engine, make_writer(config.settings.ledger, clock), config.settings.ledger.path, hashing, clock,
                  username="root-admin", identity="chat.example.test", password=PASSWORD)
    finally:
        hashing.close()
        engine.dispose()


@pytest.fixture
def app(migrated):
    application = create_app(migrated)
    with TestClient(application, base_url="https://chat.example.test") as client:
        application.state.clock = FixedClock(START)
        yield application, client, migrated


@pytest.fixture
def ready(migrated):
    do_setup(migrated)
    application = create_app(migrated)
    with TestClient(application, base_url="https://chat.example.test") as client:
        application.state.clock = FixedClock(START)
        yield application, client, migrated


def register(client: TestClient, origin: str | None = ORIGIN, **body):  # noqa: ANN201
    payload = {"username": "alice", "password": PASSWORD} | body
    headers = {"Origin": origin} if origin else {}
    return client.post("/api/v1/registrations", json=payload, headers=headers)


def query(application, sql: str, **params):  # noqa: ANN001, ANN201
    with application.state.engine.connect() as c:
        return c.execute(text(sql), params).all()


def accounts(application) -> int:  # noqa: ANN001
    return query(application, "SELECT count(*) FROM accounts WHERE NOT instance_administrator")[0][0]


# T1, T4, T41
def test_t1_t4_registration_creates_one_account_and_signs_it_in(ready) -> None:
    application, client, _ = ready
    response = register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["account"]["username"] == "alice" and body["account"]["display_name"] == "alice"
    assert set(body) == {"account"} and set(body["account"]) == {"id", "username", "display_name"}
    assert accounts(application) == 1
    cookie = response.headers["set-cookie"]
    name, value = cookie.split(";")[0].split("=", 1)
    assert name == COOKIE_NAME and response.headers["cache-control"] == "no-store"
    for attribute in ("Path=/", "Secure", "HttpOnly", "SameSite=Lax", "Expires=", "Max-Age=2592000"):
        assert attribute in cookie
    assert "Domain" not in cookie
    rows = query(application, "SELECT account_id FROM sessions WHERE credential_digest = :d", d=digest(value))
    assert [r[0] for r in rows] == [body["account"]["id"]]  # the cookie names the new session (read: stage 5)
    for table in ("memberships", "invitations"):  # created by later stages; none exist to create yet
        assert not query(application, "SELECT 1 FROM pg_tables WHERE tablename = :t", t=table)


def test_t41_a_display_name_is_optional_and_an_extra_field_is_refused(ready) -> None:
    application, client, _ = ready
    named = register(client, display_name="  Alice Liddell  ")
    assert named.status_code == 201 and named.json()["account"]["display_name"] == "Alice Liddell"
    extra = register(client, username="bob", email="bob@example.test")
    assert extra.status_code == 422 and extra.json()["details"]["fields"][0]["field"] == "(unknown field)"
    assert accounts(application) == 1
    columns = {r[0] for r in query(application, "SELECT column_name FROM information_schema.columns"
                                                " WHERE table_name = 'accounts'")}
    assert not any("mail" in c for c in columns)


# T2, T3
def test_t2_duplicate_username_is_refused_case_insensitively(ready) -> None:
    application, client, _ = ready
    assert register(client).status_code == 201
    for name in ("alice", "Alice", "ALICE"):
        response = register(client, username=name)
        assert response.status_code == 409 and response.json()["domain_error"] == "UsernameAlreadyTaken"
    assert accounts(application) == 1
    assert query(application, "SELECT count(*) FROM credentials")[0][0] == 2  # alice and the administrator


def test_t3_concurrent_duplicate_registration_commits_once(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, _ = ready
    results: list[int] = []
    barrier = threading.Barrier(4)
    real = application.state.hashing.hash

    def hash_then_wait(password: str) -> str:
        stored = real(password)
        barrier.wait(10)  # every insert races after hashing; the losers block on the unique index
        return stored

    monkeypatch.setattr(application.state.hashing, "hash", hash_then_wait)

    def run() -> None:
        results.append(register(client).status_code)

    threads = [threading.Thread(target=run) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [201, 409, 409, 409]
    assert query(application, "SELECT count(*) FROM accounts WHERE username = 'alice'")[0][0] == 1


# T5 (sign-in itself is stage 4; here the library's verification stands in for it)
def test_t5_the_password_is_stored_only_as_argon2id(ready) -> None:
    application, client, _ = ready
    first = register(client)
    second = register(client, username="bob")
    stored = [r[0] for r in query(application, "SELECT c.hash FROM credentials c JOIN accounts a"
                                               " ON a.id = c.account_id WHERE a.username IN ('alice', 'bob')")]
    assert len(stored) == 2 and stored[0] != stored[1]
    for value in stored:
        assert value.startswith("$argon2id$v=19$m=65536,t=3,p=1$") and PASSWORD not in value
        assert application.state.hashing.verify(value, PASSWORD)
    for response in (first, second):
        assert PASSWORD not in response.text and "argon2" not in response.text


# T27
def test_t27_registration_is_closed_before_setup_and_open_after(app) -> None:
    application, client, config = app
    response = register(client)
    assert response.status_code == 409 and response.json()["domain_error"] == "SetupRequired"
    assert query(application, "SELECT count(*) FROM accounts")[0][0] == 0
    do_setup(config)
    assert register(client).status_code == 201


# P45 order and the policy
def test_p45_origin_is_checked_first(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, _ = ready
    monkeypatch.setattr(application.state.hashing, "hash", lambda *_: pytest.fail("hashed"))
    for origin in (None, "https://evil.example", "http://chat.example.test"):
        response = register(client, origin=origin, password="x")
        assert response.status_code == 403 and response.json()["domain_error"] == "OriginNotApproved"


def test_p45_t23_rate_limited_and_malformed_requests_do_no_hashing(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, _ = ready
    application.state.rate_limits = RateLimits(RateLimitsConfig(registration_per_source=3), application.state.clock)
    hashed: list[str] = []
    real = application.state.hashing.hash
    monkeypatch.setattr(application.state.hashing, "hash", lambda p: hashed.append(p) or real(p))
    for _ in range(3):  # a test-supplied registration limit per source
        assert register(client, username="x", password="short").status_code == 422  # malformed: counted, not hashed
    limited = register(client, username="carol")
    assert limited.status_code == 429 and limited.json()["domain_error"] == "RateLimited"
    assert limited.headers["retry-after"] == "3600"
    assert hashed == []


@pytest.mark.parametrize(("password", "error"), [("short", "PasswordTooShort"), ("x" * 129, "PasswordTooLong"),
                                                 ("1qaz2wsx3edc", "PasswordTooCommon"),
                                                 ("1QAZ2WSX3EDC", "PasswordTooCommon")])
def test_the_password_policy_names_the_rule(ready, password: str, error: str) -> None:
    _, client, _ = ready
    response = register(client, password=password)
    assert response.status_code == 422 and response.json()["domain_error"] == error
    assert password not in response.text


def test_the_common_password_list_is_bundled_and_large_enough() -> None:
    assert len(entries()) >= 10_000 and is_common("1qaz2wsx3edc") and not is_common(PASSWORD)


def test_p4_a_held_session_is_replaced(ready) -> None:
    application, client, _ = ready
    first = register(client)
    held = first.headers["set-cookie"].split(";")[0].split("=", 1)[1]
    second = client.post("/api/v1/registrations", json={"username": "bob", "password": PASSWORD},
                         headers={"Origin": ORIGIN, "Cookie": f"{COOKIE_NAME}={held}"})
    assert second.status_code == 201
    assert not query(application, "SELECT 1 FROM sessions WHERE credential_digest = :d", d=digest(held))
    assert query(application, "SELECT count(*) FROM sessions")[0][0] == 1


def test_published_refusals_use_the_envelope() -> None:
    import json
    from pathlib import Path

    schema = json.loads((Path(__file__).resolve().parents[1] / "src/concord/openapi.json").read_text())
    responses = schema["paths"]["/api/v1/registrations"]["post"]["responses"]
    for status in ("403", "409", "422", "429"):
        ref = responses[status]["content"]["application/json"]["schema"]["$ref"]
        assert ref.endswith("/ErrorEnvelope")
    assert "HTTPValidationError" not in json.dumps(schema)
