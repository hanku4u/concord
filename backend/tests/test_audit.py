"""`03` stage 1: the audit writer (T51, T56, T59, and the writer half of T72)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import pytest
import sqlalchemy
from sqlalchemy import text

from concord.audit import AuditAction, AuditEvent, TargetType, record, record_denied
from concord.clock import FixedClock
from concord.db.engine import make_engine
from concord.errors import DomainError
from concord.ids import new_id

pytestmark = pytest.mark.db

CLOCK = FixedClock(datetime(2026, 11, 28, 12, 0, tzinfo=UTC))
FIELDS = ["id", "occurred_at", "actor_kind", "actor_id", "action", "target_type", "target_id", "server_id",
          "outcome"]


def rows(engine: sqlalchemy.Engine) -> list[dict]:
    with engine.connect() as connection:
        return [dict(r._mapping) for r in connection.execute(text("SELECT * FROM audit_records ORDER BY id"))]


def event(**overrides) -> AuditEvent:
    values = dict(action=AuditAction.SERVER_DELETE, target_type=TargetType.SERVER, target_id=new_id(),
                  actor_id=new_id(), server_id=None)
    values.update(overrides)
    return AuditEvent(**values)


# T51 — the decided fields, and no way to carry content or a credential.
def test_t51_record_holds_only_the_decided_fields(migrated) -> None:
    engine = make_engine(migrated.settings.database, "runtime")
    ev = event(server_id=new_id())
    with engine.begin() as connection:
        record(connection, ev, CLOCK)
    [row] = rows(engine)
    assert list(row) == FIELDS
    assert (row["actor_kind"], row["actor_id"], row["action"], row["outcome"]) == (
        "account", ev.actor_id, "server_delete", "succeeded")
    assert row["occurred_at"] == CLOCK.now()
    engine.dispose()


@pytest.mark.parametrize("field", ["target_id", "actor_id", "server_id"])
def test_t51_free_text_cannot_reach_a_record(field: str) -> None:
    with pytest.raises(ValueError):
        event(**{field: "hello, this is the message body"})
    with pytest.raises(ValueError):
        event(**{field: "concord-test-secret-session-credential"})


def test_operator_actor_has_no_account(migrated) -> None:
    engine = make_engine(migrated.settings.database, "runtime")
    with engine.begin() as connection:
        record(connection, event(action=AuditAction.INSTANCE_ADMINISTRATOR_GRANT, target_type=TargetType.ACCOUNT,
                                 actor_id=None), CLOCK)
    [row] = rows(engine)
    assert row["actor_kind"] == "operator" and row["actor_id"] is None
    engine.dispose()


# T56 — records survive a restart of the store.
def test_t56_records_survive_a_restart(migrated) -> None:
    engine = make_engine(migrated.settings.database, "runtime")
    with engine.begin() as connection:
        record(connection, event(), CLOCK)
    engine.dispose()
    reopened = make_engine(migrated.settings.database, "runtime")
    assert len(rows(reopened)) == 1
    reopened.dispose()


def test_runtime_role_can_only_append(migrated) -> None:
    engine = make_engine(migrated.settings.database, "runtime")
    with engine.begin() as connection:
        record(connection, event(), CLOCK)
    for statement in ("UPDATE audit_records SET outcome = 'denied'", "DELETE FROM audit_records",
                      "TRUNCATE audit_records"):
        with engine.connect() as connection, pytest.raises(sqlalchemy.exc.ProgrammingError):
            connection.execute(text(statement))
    engine.dispose()


# T59 — an audited action fails when its record cannot be written, and changes no state.
def test_t59_action_fails_with_its_record(migrated) -> None:
    admin = make_engine(migrated.settings.database, "migration")
    with admin.begin() as connection:
        connection.execute(text("CREATE TABLE widgets (id text primary key)"))
        connection.execute(text("GRANT SELECT, INSERT ON widgets TO concord_runtime"))
        connection.execute(text("REVOKE INSERT ON audit_records FROM concord_runtime"))
    engine = make_engine(migrated.settings.database, "runtime")
    with pytest.raises(DomainError) as info:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO widgets VALUES ('w1')"))
            record(connection, event(), CLOCK)
    assert info.value.domain_error == "AuditWriteFailed"
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM widgets")).scalar_one() == 0
    with admin.begin() as connection:
        connection.execute(text("GRANT INSERT ON audit_records TO concord_runtime"))
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO widgets VALUES ('w1')"))
        record(connection, event(), CLOCK)
    assert len(rows(engine)) == 1
    engine.dispose()
    admin.dispose()


# T72 (writer half) — a denied record is written after the refusal, and a failure to write it never raises.
def test_t72_denied_record_is_written_separately(migrated) -> None:
    engine = make_engine(migrated.settings.database, "runtime")
    record_denied(engine, event(), CLOCK)
    [row] = rows(engine)
    assert row["outcome"] == "denied"
    engine.dispose()


def test_t72_denied_write_failure_is_logged_not_raised(migrated, caplog: pytest.LogCaptureFixture) -> None:
    admin = make_engine(migrated.settings.database, "migration")
    with admin.begin() as connection:
        connection.execute(text("REVOKE INSERT ON audit_records FROM concord_runtime"))
    engine = make_engine(migrated.settings.database, "runtime")
    caplog.set_level(logging.ERROR)
    record_denied(engine, event(), CLOCK)  # must not raise
    assert "denied audit record not written" in caplog.text
    engine.dispose()
    admin.dispose()


def test_t59_caught_failure_still_cannot_commit_the_action(migrated) -> None:
    admin = make_engine(migrated.settings.database, "migration")
    with admin.begin() as connection:
        connection.execute(text("CREATE TABLE widgets (id text primary key)"))
        connection.execute(text("GRANT SELECT, INSERT ON widgets TO concord_runtime"))
        connection.execute(text("REVOKE INSERT ON audit_records FROM concord_runtime"))
    engine = make_engine(migrated.settings.database, "runtime")
    with engine.connect() as connection:
        connection.execute(text("INSERT INTO widgets VALUES ('w1')"))
        with pytest.raises(DomainError):
            record(connection, event(), CLOCK)
        with pytest.raises(sqlalchemy.exc.DBAPIError):  # the transaction is aborted: no further work runs
            connection.execute(text("INSERT INTO widgets VALUES ('w2')"))
        try:
            connection.commit()  # a careless caller commits anyway; PostgreSQL turns it into a rollback
        except sqlalchemy.exc.DBAPIError:
            pass
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM widgets")).scalar_one() == 0
    engine.dispose()
    admin.dispose()


def test_vocabulary_in_code_matches_the_table_constraints() -> None:
    import importlib

    revision = importlib.import_module("concord.migrations.versions.0002_audit_records")
    assert set(revision.ACTIONS) == {a.value for a in AuditAction}
    assert set(revision.TARGET_TYPES) == {t.value for t in TargetType}


def test_raw_insert_of_free_text_is_refused_by_the_table(migrated) -> None:
    engine = make_engine(migrated.settings.database, "runtime")
    with engine.connect() as connection, pytest.raises(sqlalchemy.exc.IntegrityError):
        connection.execute(text(
            "INSERT INTO audit_records VALUES ('aaaaaaaaaaaaaaaaaaaaaa', now(), 'account', 'aaaaaaaaaaaaaaaaaaaaaa',"
            " 'server_delete', 'server', 'the message body text', NULL, 'succeeded')"))
    engine.dispose()
