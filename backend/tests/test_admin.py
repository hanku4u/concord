"""`02` stage 7: audit and the operator administrator commands (P41, P42, P49; T30, T46, T53)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.app import create_app
from concord.cli import main
from concord.clock import FixedClock
from concord.db.engine import make_engine
from concord.errors import OperatorRefusal
from concord.ledger.storage import FileLedgerStorage
from concord.ledger.writer import LedgerWriter
from concord.operator import set_instance_administrator
from test_registration import ORIGIN, PASSWORD, START, do_setup
from test_sessions import call, read, read_id, sign_in, token_for

pytestmark = pytest.mark.db


@pytest.fixture
def ready(migrated):
    do_setup(migrated)
    application = create_app(migrated)
    with TestClient(application, base_url="https://chat.example.test") as client:
        application.state.clock = FixedClock(START)
        for name in ("alice", "bob"):
            call(client, "post", "/registrations", json={"username": name, "password": PASSWORD},
                 headers={"Origin": ORIGIN})
        yield application, client, migrated


def writer(config) -> LedgerWriter:  # noqa: ANN001
    path = config.settings.ledger.path
    return LedgerWriter(FileLedgerStorage(path), path, FixedClock(START))


def q(application, sql: str, **params):  # noqa: ANN001, ANN201
    with application.state.engine.connect() as c:
        return c.execute(text(sql), params).all()


def actions(config) -> list[tuple[str | None, dict]]:  # noqa: ANN001
    return [(e.action, e.targets) for e in FileLedgerStorage(config.settings.ledger.path).entries()
            if e.kind == "action"]


def grant(application, config, username: str, *, grant: bool = True):  # noqa: ANN001, ANN201
    return set_instance_administrator(application.state.engine, writer(config), FixedClock(START), username,
                                      grant=grant)


def account_id(application, username: str) -> str:  # noqa: ANN001
    return q(application, "SELECT id FROM accounts WHERE username = :u", u=username)[0][0]


# T53
def test_t53_grant_and_revoke_take_effect_and_are_audited_and_ledgered(ready) -> None:
    application, client, config = ready
    bob = account_id(application, "bob")
    session = sign_in(client, "bob")
    before = len(actions(config))
    outcome = grant(application, config, "Bob")
    assert outcome.changed and q(application, "SELECT instance_administrator FROM accounts WHERE id = :a", a=bob)[0][0]
    assert len(actions(config)) == before + 1  # exactly one ledger entry
    assert actions(config)[-1] == ("instance_administrator_grant", {"account": bob})
    entry = [e for e in FileLedgerStorage(config.settings.ledger.path).entries() if e.kind == "action"][-1]
    assert entry.time == START.isoformat()
    record = q(application, "SELECT actor_kind, actor_id, action, target_type, target_id, outcome FROM audit_records"
                            " WHERE target_id = :b", b=bob)[0]
    assert tuple(record) == ("operator", None, "instance_administrator_grant", "account", bob, "succeeded")
    # Takes effect on the next check without a new sign-in: listing another account's sessions is now allowed.
    alice = account_id(application, "alice")
    assert call(client, "get", f"/accounts/{alice}/sessions", cookie=session).status_code == 200
    assert grant(application, config, "bob", grant=False).changed
    assert actions(config)[-1] == ("instance_administrator_revoke", {"account": bob})
    assert read(client, session).status_code == 200  # sessions stay valid
    assert call(client, "get", f"/accounts/{alice}/sessions", cookie=session).status_code == 403


def test_t53_no_ops_and_refusals_change_nothing(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, config = ready
    grant(application, config, "bob")
    before = (actions(config), q(application, "SELECT count(*) FROM audit_records")[0][0])
    assert not grant(application, config, "bob").changed  # a repeated grant
    assert not grant(application, config, "alice", grant=False).changed  # a revoke from a non-holder
    with pytest.raises(OperatorRefusal) as unknown:
        grant(application, config, "nobody")
    assert unknown.value.code == "AccountNotFound"
    import concord.operator as operator_module

    monkeypatch.setattr(operator_module, "servers_left_without_administrator", lambda c, a: ["SERVER"])
    with pytest.raises(OperatorRefusal) as adm9:
        grant(application, config, "bob", grant=False)
    assert adm9.value.code == "ServerRequiresAdministrator"
    assert (actions(config), q(application, "SELECT count(*) FROM audit_records")[0][0]) == before
    assert q(application, "SELECT instance_administrator FROM accounts WHERE username = 'bob'")[0][0]


def test_t53_before_setup_the_commands_refuse(migrated) -> None:
    engine = make_engine(migrated.settings.database, "runtime")
    try:
        with pytest.raises(OperatorRefusal) as info:
            set_instance_administrator(engine, writer(migrated), FixedClock(START), "bob", grant=True)
        assert info.value.code == "SetupRequired"
    finally:
        engine.dispose()


def test_t53_the_cli_reports_named_outcomes(ready) -> None:
    _, _, config = ready
    path = str(config.settings.ledger.path.parent / "concord.toml")
    runner = CliRunner()
    first = runner.invoke(main, ["admin", "grant", "--config", path, "--username", "bob"])
    assert first.exit_code == 0 and "granted" in first.output
    again = runner.invoke(main, ["admin", "grant", "--config", path, "--username", "bob"])
    assert again.exit_code == 0 and "nothing changed" in again.output
    missing = runner.invoke(main, ["admin", "revoke", "--config", path, "--username", "nobody"])
    assert missing.exit_code == 1 and "AccountNotFound" in missing.output


# T30
def test_t30_an_instance_administrator_ends_one_or_all_sessions_audited(ready) -> None:
    application, client, config = ready
    grant(application, config, "alice")
    admin = sign_in(client)
    one, two, three = (sign_in(client, "bob") for _ in range(3))
    bob = account_id(application, "bob")
    token = token_for(client, admin)
    assert call(client, "delete", f"/accounts/{bob}/sessions/{read_id(application, one)}", cookie=admin,
                token=token).status_code == 204
    assert read(client, one).status_code == 401 and read(client, two).status_code == 200
    assert call(client, "delete", f"/accounts/{bob}/sessions", cookie=admin, token=token).status_code == 204
    assert read(client, two).status_code == 401 and read(client, three).status_code == 401
    rows = q(application, "SELECT * FROM audit_records WHERE action = 'session_end_by_administrator'")
    assert len(rows) == 2
    dumped = json.dumps([[str(v) for v in r] for r in rows])
    for secret in (one, two, three, admin, PASSWORD):
        assert secret not in dumped
    # Another instance administrator's sessions may be ended too.
    grant(application, config, "bob")
    other = sign_in(client, "bob")
    assert call(client, "delete", f"/accounts/{bob}/sessions", cookie=admin, token=token).status_code == 204
    assert read(client, other).status_code == 401


def test_t30_a_non_administrator_is_refused_and_recorded_as_denied(ready) -> None:
    application, client, _ = ready
    attacker, victim = sign_in(client), sign_in(client, "bob")
    bob = account_id(application, "bob")
    response = call(client, "delete", f"/accounts/{bob}/sessions", cookie=attacker, token=token_for(client, attacker))
    assert response.status_code == 403 and response.json()["domain_error"] == "Forbidden"
    assert read(client, victim).status_code == 200
    denied = q(application, "SELECT outcome, actor_id, target_id FROM audit_records"
                            " WHERE action = 'session_end_by_administrator'")
    assert [tuple(r) for r in denied] == [("denied", account_id(application, "alice"), bob)]


def test_t30_no_operation_resets_another_accounts_password() -> None:
    """Operations on another account (`/accounts/{account}`) never set, reset, or recover its password, and none takes
    a password field. The own-account password change (stage 8) is under `/account`, not `/accounts`."""
    schema = json.loads((Path(__file__).resolve().parents[1] / "src/concord/openapi.json").read_text())
    for path, operations in schema["paths"].items():
        if "{account}" not in path:
            continue
        for operation in operations.values():
            name = (operation.get("operationId", "") + path).lower()
            assert not any(word in name for word in ("password", "reset", "recover")), path
            assert "requestBody" not in operation, path


# T46, P41
def test_t46_the_record_survives_a_restart(ready) -> None:
    application, client, config = ready
    grant(application, config, "alice")
    admin = sign_in(client)
    bob = account_id(application, "bob")
    sign_in(client, "bob")
    call(client, "delete", f"/accounts/{bob}/sessions", cookie=admin, token=token_for(client, admin))
    restarted = create_app(config)
    with TestClient(restarted):
        with restarted.state.engine.connect() as c:
            row = c.execute(text("SELECT occurred_at, actor_kind, actor_id, action, target_type, target_id, outcome"
                                 " FROM audit_records WHERE action = 'session_end_by_administrator'")).one()
    assert row.actor_kind == "account" and row.target_id == bob and row.outcome == "succeeded"
    dumped = " ".join(str(v) for v in row)
    assert PASSWORD not in dumped and admin not in dumped and "argon2" not in dumped


def test_t46_a_failed_audit_write_fails_the_action_and_changes_nothing(ready, monkeypatch: pytest.MonkeyPatch) -> None:
    application, client, config = ready
    grant(application, config, "alice")
    admin = sign_in(client)
    victim = sign_in(client, "bob")
    bob = account_id(application, "bob")
    import concord.audit as audit_module

    real = audit_module._INSERT
    monkeypatch.setattr(audit_module, "_INSERT", text("INSERT INTO no_such_audit_table VALUES (1)"))
    response = call(client, "delete", f"/accounts/{bob}/sessions", cookie=admin, token=token_for(client, admin))
    monkeypatch.setattr(audit_module, "_INSERT", real)
    assert response.status_code == 500 and response.json()["domain_error"] == "AuditWriteFailed"
    assert read(client, victim).status_code == 200  # nothing changed


def test_r6p_an_administrators_not_found_is_recorded_as_denied(ready) -> None:
    application, client, config = ready
    grant(application, config, "alice")
    admin = sign_in(client)
    bob = account_id(application, "bob")
    ghost = "AAAAAAAAAAAAAAAAAAAAAA"
    for path in (f"/accounts/{ghost}/sessions", f"/accounts/{bob}/sessions/{ghost}"):
        assert call(client, "delete", path, cookie=admin, token=token_for(client, admin)).status_code == 404
    denied = q(application, "SELECT outcome, target_type, target_id FROM audit_records"
                            " WHERE action = 'session_end_by_administrator' ORDER BY target_type")
    assert [tuple(r) for r in denied] == [("denied", "account", ghost), ("denied", "session", ghost)]


def test_ending_all_sessions_of_an_account_with_none_records_nothing(ready) -> None:
    application, client, config = ready
    grant(application, config, "alice")
    admin = sign_in(client)
    bob = account_id(application, "bob")
    with application.state.engine.begin() as c:
        c.execute(text("DELETE FROM sessions WHERE account_id = :a"), {"a": bob})
    assert call(client, "delete", f"/accounts/{bob}/sessions", cookie=admin,
                token=token_for(client, admin)).status_code == 204
    assert not q(application, "SELECT 1 FROM audit_records WHERE action = 'session_end_by_administrator'")


# `10` T36 (UI-1)
def test_t36_the_session_read_carries_the_instance_administrator_flag(ready) -> None:
    from test_sessions import read, sign_in

    _, client, config = ready
    setup_account, plain = sign_in(client, "root-admin"), sign_in(client, "alice")
    assert read(client, setup_account).json()["instance_administrator"] is True
    assert read(client, plain).json()["instance_administrator"] is False
    # Through the operator CLI, as `10` T36 states. No server exists yet, so the revoke cannot be refused for leaving
    # one without an administrator.
    path = str(config.settings.ledger.path.parent / "concord.toml")
    runner = CliRunner()
    assert runner.invoke(main, ["admin", "grant", "--config", path, "--username", "alice"]).exit_code == 0
    assert runner.invoke(main, ["admin", "revoke", "--config", path, "--username", "root-admin"]).exit_code == 0
    assert read(client, plain).json()["instance_administrator"] is True  # the next read, with no new sign-in
    assert read(client, setup_account).json()["instance_administrator"] is False
