"""`02` stage 9: operator-assisted recovery (P38; T51, T54, T55, and T56's reset case)."""

from __future__ import annotations

import base64
import logging
from datetime import timedelta

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.app import create_app
from concord.cli import main
from concord.clock import FixedClock
from concord.config import RateLimitsConfig
from concord.errors import DomainError, OperatorRefusal
from concord.ledger.storage import FileLedgerStorage, LedgerStorageError
from concord.ledger.writer import LedgerWriter
from concord.operator import reset_password
from concord.ratelimit import RateLimits
from test_registration import ORIGIN, PASSWORD, START, do_setup
from test_sessions import call, read, sign_in, token_for

pytestmark = pytest.mark.db
NEW = "a fresh passphrase after the reset"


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


def reset(application, config, username: str = "alice", **kw) -> str:  # noqa: ANN001
    path = config.settings.ledger.path
    writer = kw.pop("writer", None) or LedgerWriter(FileLedgerStorage(path), path, application.state.clock)
    return reset_password(application.state.engine, writer, application.state.hashing, application.state.clock,
                          username)


def attempt(client: TestClient, password: str):  # noqa: ANN201
    return call(client, "post", "/sessions", json={"username": "alice", "password": password},
                headers={"Origin": ORIGIN})


def cookie_of(response) -> str:  # noqa: ANN001
    return response.headers["set-cookie"].split(";")[0].split("=", 1)[1]


def q(application, sql: str, **params):  # noqa: ANN001, ANN201
    with application.state.engine.connect() as c:
        return c.execute(text(sql), params).all()


def password_entries(config) -> list[dict]:  # noqa: ANN001
    return [e.targets for e in FileLedgerStorage(config.settings.ledger.path).entries()
            if e.kind == "action" and e.action == "password_change"]


# T51
def test_t51_reset_ends_sessions_and_is_audited_and_ledgered(ready, caplog: pytest.LogCaptureFixture) -> None:
    application, client, config = ready
    one, two = sign_in(client), sign_in(client)
    account = q(application, "SELECT id FROM accounts WHERE username = 'alice'")[0][0]
    with caplog.at_level(logging.DEBUG):
        one_time = reset(application, config)
    assert read(client, one).status_code == 401 and read(client, two).status_code == 401
    assert attempt(client, PASSWORD).status_code == 401
    audit = q(application, "SELECT actor_kind, target_id FROM audit_records"
                           " WHERE action = 'password_reset_by_operator'")
    assert [tuple(r) for r in audit] == [("operator", account)]
    assert password_entries(config) == [{"account": account}]
    dumped = str(list(FileLedgerStorage(config.settings.ledger.path).entries())) + caplog.text
    dumped += str(q(application, "SELECT * FROM audit_records"))
    assert one_time not in dumped and "argon2" not in str(password_entries(config))


def test_t51_a_restore_locked_account_signs_in_only_after_the_reset(ready) -> None:
    application, client, config = ready
    with application.state.engine.begin() as c:  # the fixture: a restore locked the account (MSG-12)
        c.execute(text("UPDATE accounts SET restore_locked = true WHERE username = 'alice'"))
    assert attempt(client, PASSWORD).json()["domain_error"] == "InvalidCredentials"
    one_time = reset(application, config)
    assert not q(application, "SELECT restore_locked FROM accounts WHERE username = 'alice'")[0][0]
    assert attempt(client, one_time).status_code == 201


def test_t51_a_deactivated_account_stays_unable_to_sign_in(ready) -> None:
    application, client, config = ready
    with application.state.engine.begin() as c:
        c.execute(text("UPDATE accounts SET state = 'deactivated' WHERE username = 'alice'"))
    one_time = reset(application, config)
    assert attempt(client, one_time).json()["domain_error"] == "InvalidCredentials"
    assert q(application, "SELECT state FROM accounts WHERE username = 'alice'")[0][0] == "deactivated"


def test_reset_refusals(ready) -> None:
    application, _, config = ready
    with pytest.raises(OperatorRefusal) as info:
        reset(application, config, "nobody")
    assert info.value.code == "AccountNotFound"


def test_reset_before_setup_is_setup_required(migrated) -> None:
    from concord.db.engine import make_engine
    from concord.passwords import PasswordHashing

    engine = make_engine(migrated.settings.database, "runtime")
    hashing = PasswordHashing(migrated.settings.passwords)
    path = migrated.settings.ledger.path
    try:
        with pytest.raises(OperatorRefusal) as info:
            reset_password(engine, LedgerWriter(FileLedgerStorage(path), path, FixedClock(START)), hashing,
                           FixedClock(START), "alice")
        assert info.value.code == "SetupRequired"
    finally:
        hashing.close()
        engine.dispose()


# T54
def test_t54_the_one_time_password_rules(ready) -> None:
    application, client, config = ready
    first = reset(application, config)
    assert len(first) == 26 and len(base64.b32decode(first + "======")) == 16
    second = reset(application, config)
    assert second != first and attempt(client, first).status_code == 401  # a second reset replaces the first
    application.state.clock.advance(timedelta(hours=24) - timedelta(seconds=1))
    signed = attempt(client, second)
    assert signed.status_code == 201
    session = cookie_of(signed)
    assert call(client, "delete", "/session", cookie=session, token=token_for(client, session)).status_code == 204
    assert attempt(client, second).json()["domain_error"] == "InvalidCredentials"  # single-use
    third = reset(application, config)
    application.state.clock.advance(timedelta(hours=24))
    assert attempt(client, third).json()["domain_error"] == "InvalidCredentials"  # exactly T + 24 h


# T55
def test_t55_a_password_change_required_session_can_do_three_things(ready) -> None:
    application, client, config = ready
    one_time = reset(application, config)
    session = cookie_of(attempt(client, one_time))
    body = read(client, session).json()
    assert body["password_change_required"] is True
    token = body["csrf_token"]
    own = q(application, "SELECT id FROM sessions WHERE password_change_required")[0][0]
    for method, path in (("get", "/account/sessions"), ("delete", f"/account/sessions/{own}"),
                         ("get", "/accounts/AAAAAAAAAAAAAAAAAAAAAA/sessions")):
        response = call(client, method, path, cookie=session, token=token)
        assert response.status_code == 403 and response.json()["domain_error"] == "PasswordChangeRequired"
    assert read(client, session).status_code == 200  # the refused state change ended nothing
    change = call(client, "post", "/account/password", cookie=session, token=token,
                  json={"current_password": one_time, "new_password": NEW})
    assert change.status_code == 204
    renewed = cookie_of(change)
    assert read(client, renewed).json()["password_change_required"] is False
    assert call(client, "get", "/account/sessions", cookie=renewed).status_code == 200
    assert attempt(client, NEW).status_code == 201 and attempt(client, one_time).status_code == 401


def test_t55_sign_out_works_for_a_restricted_session(ready) -> None:
    application, client, config = ready
    session = cookie_of(attempt(client, reset(application, config)))
    assert call(client, "delete", "/session", cookie=session, token=token_for(client, session)).status_code == 204


def test_an_expired_one_time_password_cannot_complete_the_change(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, config = ready
    one_time = reset(application, config)
    session = cookie_of(attempt(client, one_time))
    token = token_for(client, session)
    application.state.clock.advance(timedelta(hours=24))
    calls: list[int] = []
    real = application.state.hashing._run
    monkeypatch.setattr(application.state.hashing, "_run", lambda fn, *a: calls.append(1) or real(fn, *a))
    response = call(client, "post", "/account/password", cookie=session, token=token,
                    json={"current_password": one_time, "new_password": NEW})
    assert response.status_code == 403 and response.json()["domain_error"] == "CurrentPasswordIncorrect"
    assert len(calls) == 1  # one dummy verification; the new password is never hashed


# T56 (the reset case)
def test_t56_a_ledger_failure_fails_the_reset(ready) -> None:
    application, client, config = ready
    session = sign_in(client)
    path = config.settings.ledger.path
    refusing = LedgerWriter(FileLedgerStorage(path), path, application.state.clock)

    def refuse(entry) -> None:  # noqa: ANN001
        raise LedgerStorageError("refused")

    refusing.storage.append = refuse  # type: ignore[method-assign]
    with pytest.raises(DomainError) as info:
        reset(application, config, writer=refusing)
    assert info.value.domain_error == "DeletionLedgerUnavailable"
    assert attempt(client, PASSWORD).status_code == 201 and read(client, session).status_code == 200
    assert not q(application, "SELECT 1 FROM audit_records WHERE action = 'password_reset_by_operator'")


def test_the_cli_shows_the_one_time_password_only_to_the_operator(ready, caplog: pytest.LogCaptureFixture) -> None:
    application, client, config = ready
    path = str(config.settings.ledger.path.parent / "concord.toml")
    with caplog.at_level(logging.DEBUG):
        result = CliRunner().invoke(main, ["account", "reset-password", "--config", path, "--username", "alice"])
    assert result.exit_code == 0
    one_time = result.output.strip().splitlines()[-1]
    assert len(one_time) == 26 and one_time not in caplog.text
    assert attempt(client, one_time).status_code == 201
