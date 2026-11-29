"""`01` stages 1 and 2: domain entities, instance-qualified identity, the ladder, and the registration rules.

`01` T1 is test_registration.py::test_t2_duplicate_username_is_refused_case_insensitively, T3 is
test_t1_t4_registration_creates_one_account_and_signs_it_in, T57 is test_t27_registration_is_closed_before_setup_and_
open_after, and T21 is test_setup.py::test_t18_setup_creates_the_instance_and_its_administrator with the
test_t20_* cases. T2, T10, T11, T58's authority half, T59, and T81 are here."""

from __future__ import annotations

import pytest
import sqlalchemy.exc
from fastapi.testclient import TestClient
from sqlalchemy import text

from concord.app import create_app
from concord.authz.ladder import Capability, Position, allows
from concord.clock import FixedClock
from concord.domain import Ref, membership, resolve_account, resolve_channel, resolve_server
from concord.ids import new_id
from test_registration import ORIGIN, PASSWORD, START, do_setup
from test_sessions import call, sign_in, token_for

pytestmark = pytest.mark.db
INSTANCE = "chat.example.test"


@pytest.fixture
def ready(migrated):
    do_setup(migrated)
    application = create_app(migrated)
    with TestClient(application, base_url="https://chat.example.test") as client:
        application.state.clock = FixedClock(START)
        yield application, client


def register(client: TestClient, username: str, **body):  # noqa: ANN201
    return call(client, "post", "/registrations", json={"username": username, "password": PASSWORD} | body,
                headers={"Origin": ORIGIN})


def account_id(application, username: str) -> str:  # noqa: ANN001
    with application.state.engine.connect() as c:
        return c.execute(text("SELECT id FROM accounts WHERE username = :u"), {"u": username}).scalar_one()


def make_server(application, owner: str) -> tuple[str, str]:  # noqa: ANN001
    server, channel = new_id(), new_id()
    with application.state.engine.begin() as c:
        c.execute(text("INSERT INTO servers (id, instance, name, created_at) VALUES (:s, :i, 'S', now())"),
                  {"s": server, "i": INSTANCE})
        c.execute(text("INSERT INTO memberships (server_id, account_id, position, joined_at)"
                       " VALUES (:s, :a, 'administrator', now())"), {"s": server, "a": owner})
        c.execute(text("INSERT INTO channels (id, server_id, name, private, created_at)"
                       " VALUES (:c, :s, 'general', false, now())"), {"c": channel, "s": server})
    return server, channel


# T10, T59
def test_t10_administrator_inherits_member_capabilities() -> None:
    grants = {"read": Position.MEMBER, "manage": Position.ADMINISTRATOR}
    assert allows(Position.ADMINISTRATOR, "read", grants) and not allows(Position.MEMBER, "manage", grants)


def test_t59_the_ladder_has_exactly_member_and_administrator(ready) -> None:
    application, client = ready
    register(client, "alice")
    alice = account_id(application, "alice")
    server, _ = make_server(application, alice)
    assert [p.name for p in Position] == ["MEMBER", "ADMINISTRATOR"]
    register(client, "bob")
    bob = account_id(application, "bob")
    with application.state.engine.begin() as c:
        c.execute(text("INSERT INTO memberships VALUES (:s, :b, 'member', now())"), {"s": server, "b": bob})
    with application.state.engine.connect() as c:
        held, plain = membership(c, server, alice), membership(c, server, bob)
    assert held is not None and held.is_server_administrator and held.effective is Position.ADMINISTRATOR
    assert plain is not None and not plain.is_server_administrator and plain.effective is Position.MEMBER
    with application.state.engine.begin() as c, pytest.raises(sqlalchemy.exc.IntegrityError):
        c.execute(text("UPDATE memberships SET position = 'owner' WHERE account_id = :a"), {"a": alice})
    assert allows(Position.MEMBER, Capability.CREATE_CHANNEL)


def test_a_member_instance_administrator_is_a_server_administrator(ready) -> None:
    application, client = ready
    register(client, "alice")
    register(client, "bob")
    alice, bob = account_id(application, "alice"), account_id(application, "bob")
    server, _ = make_server(application, alice)
    with application.state.engine.begin() as c:
        c.execute(text("INSERT INTO memberships VALUES (:s, :b, 'member', now())"), {"s": server, "b": bob})
        assert not membership(c, server, bob).is_server_administrator
        c.execute(text("UPDATE accounts SET instance_administrator = true WHERE id = :b"), {"b": bob})
        assert membership(c, server, bob).is_server_administrator  # ADM-6


def test_at_most_one_membership_per_server(ready) -> None:
    application, client = ready
    register(client, "alice")
    alice = account_id(application, "alice")
    server, _ = make_server(application, alice)
    with application.state.engine.begin() as c, pytest.raises(sqlalchemy.exc.IntegrityError):
        c.execute(text("INSERT INTO memberships VALUES (:s, :a, 'member', now())"), {"s": server, "a": alice})


# T11
def test_t11_identity_is_instance_qualified(ready) -> None:
    application, client = ready
    register(client, "alice")
    alice = account_id(application, "alice")
    server, channel = make_server(application, alice)
    with application.state.engine.connect() as c:
        assert resolve_account(c, Ref(INSTANCE, alice)) == alice
        assert resolve_server(c, Ref(INSTANCE, server)) == server
        assert resolve_channel(c, Ref(INSTANCE, channel)) == channel
        # A deployment holds one instance, so a second can't exist here; a reference qualified with another instance
        # stands in for "instance B's identifier 7".
        other = "other.example.test"
        assert resolve_account(c, Ref(other, alice)) is None
        assert resolve_server(c, Ref(other, server)) is None
        assert resolve_channel(c, Ref(other, channel)) is None


# T2, T81
def test_t2_a_duplicate_display_name_is_allowed(ready) -> None:
    application, client = ready
    assert register(client, "alice", display_name="Alice").status_code == 201
    assert register(client, "alicia", display_name="Alice").status_code == 201


def test_t81_username_and_display_name_rules(ready) -> None:
    application, client = ready
    assert register(client, "alice").status_code == 201
    cases = {"Alice": "UsernameAlreadyTaken", "ab": "UsernameInvalid", "a" * 33: "UsernameInvalid",
             "bob.": "UsernameInvalid", "-bob": "UsernameInvalid", "admin": "UsernameReserved"}
    for name, error in cases.items():
        assert register(client, name).json()["domain_error"] == error, name
    bob = register(client, "bob")
    assert bob.status_code == 201 and bob.json()["account"]["display_name"] == "bob"
    for bad in ("x" * 65, "   "):
        assert register(client, "carol", display_name=bad).json()["domain_error"] == "DisplayNameInvalid"
    bob_session = sign_in(client, "bob")
    blank = call(client, "patch", "/account", cookie=bob_session, token=token_for(client, bob_session),
                 json={"display_name": "   "})
    assert blank.status_code == 422 and blank.json()["domain_error"] == "DisplayNameInvalid"


def test_t81_only_the_account_changes_its_display_name(ready) -> None:
    application, client = ready
    register(client, "bob")
    register(client, "alice")
    bob, alice = sign_in(client, "bob"), sign_in(client, "alice")
    changed = call(client, "patch", "/account", cookie=bob, token=token_for(client, bob),
                   json={"display_name": "  Bobby  "})
    assert changed.status_code == 200 and changed.json()["display_name"] == "Bobby"
    # No operation takes another account: alice's change applies to alice only.
    call(client, "patch", "/account", cookie=alice, token=token_for(client, alice), json={"display_name": "Al"})
    with application.state.engine.connect() as c:
        rows = c.execute(text("SELECT username, display_name FROM accounts WHERE username IN ('alice', 'bob')"))
        names = {r.username: r.display_name for r in rows}
    assert names == {"alice": "Al", "bob": "Bobby"}
    restored = call(client, "patch", "/account", cookie=bob, token=token_for(client, bob),
                    json={"display_name": ""})
    assert restored.json()["display_name"] == "bob"  # an empty value restores the username default
    invalid = call(client, "patch", "/account", cookie=bob, token=token_for(client, bob),
                   json={"display_name": "x" * 65})
    assert invalid.status_code == 422 and invalid.json()["domain_error"] == "DisplayNameInvalid"
    rename = call(client, "patch", "/account", cookie=bob, token=token_for(client, bob),
                  json={"username": "robert"})
    assert rename.status_code == 422  # the username never changes (Q2c)


# T58
def test_t58_the_first_registrant_is_never_promoted(ready) -> None:
    application, client = ready
    for name in ("first", "second"):
        register(client, name)
        with application.state.engine.connect() as c:
            assert not c.execute(text("SELECT instance_administrator FROM accounts WHERE username = :u"),
                                 {"u": name}).scalar_one()


def test_departure_clears_grants_and_creator_entitlement(ready) -> None:
    """The database ties grants and creator entitlement to the membership (SRV-8; Q10a–c; R4e)."""
    application, client = ready
    register(client, "alice")
    register(client, "bob")
    alice, bob = account_id(application, "alice"), account_id(application, "bob")
    server, _ = make_server(application, alice)
    private = new_id()
    with application.state.engine.begin() as c:
        c.execute(text("INSERT INTO memberships VALUES (:s, :b, 'member', now())"), {"s": server, "b": bob})
        c.execute(text("INSERT INTO channels (id, server_id, name, private, creator_account_id, created_at)"
                       " VALUES (:c, :s, 'secret', true, :b, now())"), {"c": private, "s": server, "b": bob})
        c.execute(text("INSERT INTO channel_grants VALUES (:c, :s, :a, now())"),
                  {"c": private, "s": server, "a": alice})
        c.execute(text("DELETE FROM memberships WHERE server_id = :s AND account_id = :b"), {"s": server, "b": bob})
        assert c.execute(text("SELECT creator_account_id FROM channels WHERE id = :c"), {"c": private}).scalar() is None
        c.execute(text("DELETE FROM memberships WHERE server_id = :s AND account_id = :a"), {"s": server, "a": alice})
        assert c.execute(text("SELECT count(*) FROM channel_grants")).scalar() == 0
    with application.state.engine.begin() as c, pytest.raises(sqlalchemy.exc.IntegrityError):
        c.execute(text("INSERT INTO channel_grants VALUES (:c, :s, :b, now())"), {"c": private, "s": server, "b": bob})


def test_an_invitation_cannot_be_both_accepted_and_revoked(ready) -> None:
    application, client = ready
    register(client, "alice")
    alice = account_id(application, "alice")
    server, _ = make_server(application, alice)
    with application.state.engine.begin() as c, pytest.raises(sqlalchemy.exc.IntegrityError):
        c.execute(text("INSERT INTO invitations VALUES (:i, :s, :a, :d, now(), now() + interval '24 hours', :a,"
                       " now(), now())"), {"i": new_id(), "s": server, "a": alice, "d": b"x" * 32})
    with application.state.engine.begin() as c, pytest.raises(sqlalchemy.exc.IntegrityError):
        c.execute(text("INSERT INTO invitations (id, server_id, issuer_account_id, code_digest, created_at,"
                       " expires_at) VALUES (:i, :s, :a, :d, now(), now() + interval '25 hours')"),
                  {"i": new_id(), "s": server, "a": alice, "d": b"y" * 32})
