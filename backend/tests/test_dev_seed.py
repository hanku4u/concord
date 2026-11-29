"""`10` "Local development", step 4: the development seed script works through the HTTP API alone and prints no
secret."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

from test_registration import ORIGIN, PASSWORD
from test_servers_channels import world  # noqa: F401

pytestmark = pytest.mark.db
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def run(a, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, second_password: str) -> str:  # noqa: ANN001
    import dev_seed

    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{PASSWORD}\n{second_password}\n"))
    assert dev_seed.main(["--username", "opsadmin", "--second-username", "erin", "--origin", ORIGIN,
                          "--password-stdin"], http=a.client) == 0
    return capsys.readouterr().out


def test_the_seed_creates_a_server_and_a_member_and_prints_no_secret(  # noqa: ANN001
        world, monkeypatch, capsys) -> None:
    a, _ = world
    chosen = "the second account's chosen passphrase"
    out = run(a, monkeypatch, capsys, chosen)
    assert out.strip() == "seeded: erin is a member of the server"
    assert PASSWORD not in out and chosen not in out
    member = a.sql("SELECT count(*) FROM memberships m JOIN accounts a ON a.id = m.account_id"
                   " WHERE a.username = 'erin'")[0][0]
    assert member == 1
    assert run(a, monkeypatch, capsys, chosen).strip() == out.strip()  # a rerun reuses both and still succeeds
    assert a.sql("SELECT count(*) FROM servers")[0][0] == 1
