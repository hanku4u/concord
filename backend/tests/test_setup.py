"""`02` stage 1: account storage, Argon2id hashing, and `concord setup` (P2, P28 to P32, P45; T18 to T20)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime
from pathlib import Path

import pytest
from click.testing import CliRunner
from sqlalchemy import text

from concord.cli import main
from concord.clock import FixedClock
from concord.config import PasswordsConfig
from concord.db.engine import make_engine
from concord.errors import DomainError, OperatorRefusal
from concord.ledger.state import analyze
from concord.ledger.startup import Mode, check
from concord.ledger.storage import FileLedgerStorage, LedgerStorageError
from concord.ledger.writer import LedgerWriter
from concord.passwords import MAX_VERIFY_BYTES, PasswordHashing
from concord.setup import instance_identity, run_setup

PASSWORD = "correct horse battery staple"
START = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


class SimulatedCrash(BaseException):
    pass


def crash() -> None:
    raise SimulatedCrash


@pytest.fixture(scope="module")
def hashing():
    h = PasswordHashing(PasswordsConfig())
    yield h
    h.close()


# P2, P45 — hashing.
def test_p2_argon2id_with_the_decided_parameters(hashing: PasswordHashing) -> None:
    stored = hashing.hash(PASSWORD)
    assert stored.startswith("$argon2id$v=19$m=65536,t=3,p=1$")
    assert PASSWORD not in stored
    assert hashing.verify(stored, PASSWORD) and not hashing.verify(stored, PASSWORD + "!")


def test_p2_password_is_nfc_normalized(hashing: PasswordHashing) -> None:
    composed, decomposed = "café au lait 1234", "café au lait 1234"
    assert hashing.verify(hashing.hash(composed), decomposed)


def test_p45_an_overlong_sign_in_password_is_refused_without_hashing(hashing: PasswordHashing,
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    stored = hashing.hash(PASSWORD)
    monkeypatch.setattr(hashing, "_run", lambda *a: pytest.fail("hashed an overlong password"))
    assert not hashing.verify(stored, "x" * (MAX_VERIFY_BYTES + 1))


def test_p45_a_full_pool_refuses_after_the_bounded_wait() -> None:
    busy = PasswordHashing(PasswordsConfig(), pool_size=1, wait_seconds=0.05)
    release = threading.Event()
    started = threading.Event()

    def hold() -> None:
        started.set()
        release.wait(5)

    holder = threading.Thread(target=busy._run, args=(hold,))
    holder.start()
    started.wait(5)
    try:
        with pytest.raises(DomainError) as info:
            busy.hash(PASSWORD)
        assert info.value.domain_error == "PasswordHashingBusy" and info.value.category == "unavailable"
    finally:
        release.set()
        holder.join()
        busy.close()


@pytest.mark.parametrize("value", ["Chat.Example.com", "https://chat.example.com", "bad_name", "-x.example",
                                   "chat..example", "a" * 64 + ".example", "chat.example.com.", ""])
def test_t18_bad_identity_is_refused(value: str) -> None:
    with pytest.raises(OperatorRefusal) as info:
        instance_identity(value)
    assert info.value.code == "InstanceIdentityInvalid"


@pytest.mark.parametrize("value", ["chat.example.com", "localhost", "xn--caf-dma.example", "a1-b.c"])
def test_t18_a_lowercase_dns_name_is_accepted(value: str) -> None:
    assert instance_identity(value) == value


# T18, T20 — setup in the database.


@pytest.fixture
def env(migrated, hashing):
    ledger_dir = migrated.settings.ledger.path
    clock = FixedClock(START)
    engine = make_engine(migrated.settings.database, "migration")  # setup's credential (`06` P15)
    yield migrated, ledger_dir, clock, engine, hashing
    engine.dispose()


def writer_for(ledger_dir: Path, clock: FixedClock, **kw) -> LedgerWriter:
    return LedgerWriter(FileLedgerStorage(ledger_dir), ledger_dir, clock, **kw)


def setup(env, *, writer: LedgerWriter | None = None, username: str = "alice-admin",
          identity: str = "chat.example.com"):  # noqa: ANN201
    _, ledger_dir, clock, engine, hashing = env
    return run_setup(engine, writer or writer_for(ledger_dir, clock), ledger_dir, hashing, clock,
                     username=username, identity=identity, password=PASSWORD)


def mode(ledger_dir: Path, clock: FixedClock, engine) -> Mode:  # noqa: ANN001
    with engine.connect() as c:
        return check(writer_for(ledger_dir, clock), c, ledger_dir).mode


def counts(engine) -> tuple[int, int, int, int]:
    with engine.connect() as c:
        return tuple(c.execute(text(f"SELECT count(*) FROM {t}")).scalar_one()  # type: ignore[return-value]
                     for t in ("instance", "accounts", "credentials", "audit_records"))


@pytest.mark.db
def test_t18_setup_creates_the_instance_and_its_administrator(env) -> None:
    _, ledger_dir, clock, engine, hashing = env
    result = setup(env, username="Alice-Admin")
    with engine.connect() as c:
        instance = c.execute(text("SELECT identity FROM instance")).scalar_one()
        account = c.execute(text("SELECT username, instance, instance_administrator, state FROM accounts")).one()
        stored = c.execute(text("SELECT hash FROM credentials WHERE account_id = :a"),
                           {"a": result.account_id}).scalar_one()
        audit = c.execute(text("SELECT action, actor_kind, target_id FROM audit_records")).one()
        anchor = c.execute(text("SELECT sequence FROM ledger_anchor")).scalar_one()
    assert instance == "chat.example.com"
    assert tuple(account) == ("alice-admin", "chat.example.com", True, "active")
    assert hashing.verify(stored, PASSWORD)  # it can sign in once sign-in exists (stage 4)
    assert tuple(audit) == ("instance_administrator_grant", "operator", result.account_id)
    entries = list(FileLedgerStorage(ledger_dir).entries())
    assert [(e.kind, e.ref) for e in entries] == [("genesis", None), ("commit", 1)] and anchor == 1
    assert mode(ledger_dir, clock, engine) == Mode.READY


@pytest.mark.db
def test_t18_bad_identity_or_username_creates_nothing(env) -> None:
    _, ledger_dir, *_ = env
    _, _, clock, engine, hashing = env
    with pytest.raises(OperatorRefusal) as common:
        run_setup(engine, writer_for(ledger_dir, clock), ledger_dir, hashing, clock, username="alice-admin",
                  identity="chat.example.com", password="1qaz2wsx3edc")
    assert common.value.code == "PasswordTooCommon"
    for kwargs, code in (({"identity": "Chat.Example.com"}, "InstanceIdentityInvalid"),
                         ({"username": "admin"}, "UsernameReserved"), ({"username": "x"}, "UsernameInvalid")):
        with pytest.raises(OperatorRefusal) as info:
            setup(env, **kwargs)
        assert info.value.code == code
    assert counts(env[3]) == (0, 0, 0, 0) and list(FileLedgerStorage(ledger_dir).entries()) == []


@pytest.mark.db
def test_t20_setup_does_not_repeat(env) -> None:
    setup(env)
    before = counts(env[3])
    with pytest.raises(OperatorRefusal) as info:
        setup(env, username="mallory")
    assert info.value.code == "SetupAlreadyCompleted" and counts(env[3]) == before


@pytest.mark.db
def test_t20_a_refused_genesis_anchor_leaves_nothing_and_a_rerun_succeeds(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    refusing = writer_for(ledger_dir, clock)

    def refuse(entry) -> None:  # noqa: ANN001
        raise LedgerStorageError("refused")

    refusing.storage.append = refuse  # type: ignore[method-assign]
    with pytest.raises(DomainError) as info:
        setup(env, writer=refusing)
    assert info.value.domain_error == "DeletionLedgerUnavailable"
    assert counts(engine) == (0, 0, 0, 0)
    setup(env)
    with engine.connect() as c:
        assert c.execute(text("SELECT sequence FROM ledger_anchor")).scalar_one() == 1


@pytest.mark.db
@pytest.mark.parametrize("times", [1, 2])
def test_t20_an_interrupted_setup_is_cancelled_by_the_next_run(env, times: int) -> None:
    _, ledger_dir, clock, engine, _ = env
    for _ in range(times):
        with pytest.raises(SimulatedCrash):
            setup(env, writer=writer_for(ledger_dir, clock, faults={"after_append": crash}))
        assert counts(engine) == (0, 0, 0, 0)
        assert mode(ledger_dir, clock, engine) == Mode.SETUP_REQUIRED
    outcome = setup(env)
    assert outcome.cancelled_interrupted
    state = analyze(list(FileLedgerStorage(ledger_dir).entries()))
    assert state.chain_ok and state.pending is None and len(state.committed) == 1
    with engine.connect() as c:
        anchor = c.execute(text("SELECT sequence FROM ledger_anchor")).scalar_one()
    assert anchor == max(state.committed)
    assert mode(ledger_dir, clock, engine) == Mode.READY


@pytest.mark.db
def test_concurrent_setups_create_one_administrator(env) -> None:
    results: list[object] = []

    def run(name: str) -> None:
        try:
            results.append(setup(env, username=name))
        except OperatorRefusal as exc:
            results.append(exc.code)
        except DomainError as exc:
            results.append(exc.domain_error)

    threads = [threading.Thread(target=run, args=(n,)) for n in ("alice-admin", "bob-admin")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert counts(env[3])[:3] == (1, 1, 1)
    assert sum(1 for r in results if not isinstance(r, str)) == 1


@pytest.mark.db
def test_setup_refuses_a_database_that_lost_its_history(env) -> None:
    _, ledger_dir, clock, engine, _ = env
    setup(env)
    admin = make_engine(env[0].settings.database, "migration")
    with admin.begin() as c:  # as if an empty database were put in front of a ledger with history
        c.execute(text("TRUNCATE instance, accounts, credentials, sessions, audit_records CASCADE"))
        c.execute(text("UPDATE ledger_anchor SET sequence = NULL, digest = NULL"))
    admin.dispose()
    with pytest.raises(OperatorRefusal) as info:
        setup(env)
    assert info.value.code == "RestoreRequired"


# The command line: the password only on standard input (T18), named refusals (P49).
def cli(config, *args: str, input: str | None = PASSWORD + "\n", env: dict | None = None):  # noqa: ANN201
    path = config.settings.ledger.path.parent / "concord.toml"
    return CliRunner().invoke(main, ["setup", "--config", str(path), "--password-stdin", *args], input=input,
                              env=env or {})


@pytest.mark.db
def test_t18_cli_reads_the_password_from_stdin(env) -> None:
    result = cli(env[0], "--username", "alice-admin", "--instance-identity", "chat.example.com")
    assert result.exit_code == 0, result.output
    assert "setup complete" in result.output and PASSWORD not in result.output


@pytest.mark.db
def test_t18_without_password_stdin_it_prompts_hidden_on_a_terminal(env, monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    prompts: list[dict] = []
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr("click.prompt", lambda text, **kw: prompts.append(kw) or PASSWORD)
    path = env[0].settings.ledger.path.parent / "concord.toml"
    from concord import cli as cli_module

    cli_module.setup.main(["--config", str(path), "--username", "alice-admin", "--instance-identity",
                           "chat.example.com"], standalone_mode=False)
    assert prompts == [{"hide_input": True, "confirmation_prompt": True}]
    assert counts(env[3])[:3] == (1, 1, 1)


@pytest.mark.db
def test_t18_without_password_stdin_and_no_terminal_it_refuses(env) -> None:
    path = env[0].settings.ledger.path.parent / "concord.toml"
    result = CliRunner().invoke(main, ["setup", "--config", str(path), "--username", "a-admin",
                                       "--instance-identity", "chat.example.com"], input=PASSWORD + "\n")
    assert result.exit_code == 2 and "PasswordSourceRefused" in result.output and counts(env[3]) == (0, 0, 0, 0)


@pytest.mark.db
def test_t18_a_bad_identity_is_refused_before_the_password_is_read(env) -> None:
    result = cli(env[0], "--username", "a-admin", "--instance-identity", "bad_name", input="")
    assert result.exit_code == 1 and "InstanceIdentityInvalid" in result.output


@pytest.mark.db
def test_t18_a_password_flag_or_environment_variable_is_refused(env) -> None:
    flagged = cli(env[0], "--username", "a-admin", "--instance-identity", "chat.example.com", "--password", PASSWORD)
    from_env = cli(env[0], "--username", "a-admin", "--instance-identity", "chat.example.com",
                   env={"CONCORD_SETUP_PASSWORD": PASSWORD})
    for result in (flagged, from_env):
        assert result.exit_code == 2 and "PasswordSourceRefused" in result.output
        assert PASSWORD not in result.output
    assert counts(env[3]) == (0, 0, 0, 0)


@pytest.mark.db
def test_p49_cli_reports_named_refusals(env) -> None:
    bad = cli(env[0], "--username", "a-admin", "--instance-identity", "Chat.Example.com")
    assert bad.exit_code == 1 and "InstanceIdentityInvalid" in bad.output
    assert cli(env[0], "--username", "a-admin", "--instance-identity", "chat.example.com").exit_code == 0
    again = cli(env[0], "--username", "b-admin", "--instance-identity", "chat.example.com")
    assert again.exit_code == 1 and "SetupAlreadyCompleted" in again.output


@pytest.mark.db
def test_p32_setup_is_logged_without_the_password(env, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("INFO", logger="concord.setup"):
        result = setup(env)
    assert result.account_id in caplog.text and "alice-admin" in caplog.text and PASSWORD not in caplog.text


# T19 — no credential ships. The wheel is built from exactly these sources (`06` T1), so scanning them covers it.
def test_t19_the_package_sources_ship_no_credential() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "concord"
    for path in root.rglob("*"):
        if path.suffix in {".py", ".json", ".toml", ".mako", ".txt"} and path.is_file():
            body = path.read_text(encoding="utf-8")
            assert "$argon2" not in body.replace("'$argon2id$%'", "").replace('"$argon2id$"', ""), path
            for marker in ("default_password", "admin_password =", "DEFAULT_ADMIN", "setup_secret"):
                assert marker not in body, (path, marker)
