"""`10` T37: UI-2's private-channel access read and its reader matrix (UI-2; SRV-5 to SRV-7; ADR 0020 R6h). `10` T38:
UI-6's can-manage flag on every channel view (ADR 0026)."""

from __future__ import annotations

import pytest

from test_memberships import server_with
from test_messages import general
from test_servers_channels import Actors, world  # noqa: F401

pytestmark = pytest.mark.db


def access(a: Actors, who: str, channel: str):  # noqa: ANN201
    return a.do(who, "get", f"/channels/{channel}/access")


def test_t37_the_access_read_follows_its_reader_matrix(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")  # alice administers it; dave is not a member
    secret = a.do("bob", "post", f"/servers/{server}/channels", json={"name": "secret", "private": True}).json()["id"]
    assert a.do("bob", "post", f"/channels/{secret}/access/{a.id('carol')}").status_code == 204
    audits = a.sql("SELECT count(*) FROM audit_records")[0][0]

    expected = {"grantees": [{"account_id": a.id("carol"), "username": "carol", "display_name": "carol"}],
                "creator": {"account_id": a.id("bob"), "username": "bob", "display_name": "bob"},
                "creator_access_revoked": False}
    for reader in ("bob", "alice"):  # the creator with access, and a server administrator
        response = access(a, reader, secret)
        assert response.status_code == 200 and response.json() == expected
    assert access(a, "carol", secret).json()["domain_error"] == "Forbidden"  # sees it, may not manage it
    assert access(a, "dave", secret).json()["domain_error"] == "NotFound"  # a non-member
    assert a.sql("SELECT count(*) FROM audit_records")[0][0] == audits  # a read, not audited

    assert a.do("alice", "delete", f"/channels/{secret}/creator-access").status_code == 204  # audited itself
    audits = a.sql("SELECT count(*) FROM audit_records")[0][0]
    assert access(a, "bob", secret).json()["domain_error"] == "NotFound"  # outside the audience now
    assert access(a, "alice", secret).json()["creator_access_revoked"] is True
    assert a.sql("SELECT count(*) FROM audit_records")[0][0] == audits  # these reads write nothing either


def test_t37_a_non_private_channel_has_no_access_list(world) -> None:
    a, _ = world
    channel = general(a, server_with(a, "bob"))
    for reader in ("alice", "bob"):  # the delegated refusal discloses no more than visibility
        assert access(a, reader, channel).json()["domain_error"] == "NotFound"


# T38, ADR 0026 (UI-6): the caller's own can-manage flag on every channel view
def test_t38_channel_views_carry_the_callers_own_can_manage_flag(world) -> None:
    a, _ = world
    server = server_with(a, "bob", "carol")  # alice administers it
    open_channel = a.do("bob", "post", f"/servers/{server}/channels", json={"name": "bobs"}).json()
    assert open_channel["can_manage"] is True  # the creator, from the create response
    secret = a.do("bob", "post", f"/servers/{server}/channels", json={"name": "secret", "private": True}).json()["id"]
    a.do("bob", "post", f"/channels/{secret}/access/{a.id('carol')}")

    def flags(who: str) -> dict[str, bool]:
        listed = a.do(who, "get", f"/servers/{server}/channels").json()["channels"]
        return {c["name"]: c["can_manage"] for c in listed}

    assert flags("bob") == {"bobs": True, "general": False, "secret": True}  # creator of both, not of general
    for view in a.do("carol", "get", f"/servers/{server}/channels").json()["channels"]:  # never names the creator
        assert set(view) == {"id", "server_id", "name", "private", "created_at", "can_manage"}
    assert flags("carol") == {"bobs": False, "general": False, "secret": False}  # a grantee does not manage
    assert flags("alice") == {"bobs": True, "general": True, "secret": True}  # a server administrator manages all
    assert a.do("carol", "get", f"/channels/{secret}").json()["can_manage"] is False  # the single read agrees
    a.do("alice", "delete", f"/channels/{secret}/creator-access")
    assert "secret" not in flags("bob")  # the revoked creator no longer sees it at all
    a.do("alice", "post", f"/channels/{secret}/creator-access")
    assert flags("bob")["secret"] is True  # restored, the creator manages again
    a.join(server, "opsadmin")  # a member instance administrator counts as a server administrator (R6m)
    assert flags("opsadmin") == {"bobs": True, "general": True, "secret": True}
