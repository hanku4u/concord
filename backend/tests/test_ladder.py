"""`03` stage 1: the ladder evaluator (T1 to T4) and the decided catalogue."""

from __future__ import annotations

from concord.authz.ladder import (
    GRANTS,
    Capability,
    Position,
    allows,
    effective_position,
    is_server_administrator,
)

TEST_GRANTS = {"cap.member": Position.MEMBER, "cap.admin": Position.ADMINISTRATOR}


def test_t1_inheritance_is_monotonic() -> None:
    assert allows(Position.MEMBER, "cap.member", TEST_GRANTS)
    assert allows(Position.ADMINISTRATOR, "cap.member", TEST_GRANTS)
    assert not allows(Position.MEMBER, "cap.admin", TEST_GRANTS)


def test_t2_an_unassigned_lower_position_still_contributes() -> None:
    # Nobody holds Member here; the evaluator never consults holders, only positions.
    assert allows(Position.ADMINISTRATOR, "cap.member", TEST_GRANTS)


def test_t3_check_resolves_by_position_not_an_assigned_set() -> None:
    assert all(allows(Position.ADMINISTRATOR, cap, TEST_GRANTS) for cap in TEST_GRANTS)


def test_t4_higher_only_capability_denied_below_and_to_non_members() -> None:
    assert not allows(Position.MEMBER, "cap.admin", TEST_GRANTS)
    assert not allows(None, "cap.admin", TEST_GRANTS)
    assert not allows(None, "cap.member", TEST_GRANTS)


def test_anything_not_granted_is_denied() -> None:
    assert not allows(Position.ADMINISTRATOR, "cap.unknown", TEST_GRANTS)
    assert not allows(Position.ADMINISTRATOR, "edit_others_messages")  # ADR 0020 Q13c: nobody may


def test_decided_catalogue() -> None:
    # Member holds exactly the floors; Administrator holds the ADM-4 powers and the R1a additions (ADR 0020 R1a).
    floors = {cap for cap, pos in GRANTS.items() if pos == Position.MEMBER}
    assert floors == {Capability.VIEW_NON_PRIVATE_CHANNELS, Capability.SEND_IN_NON_PRIVATE_CHANNELS,
                      Capability.CREATE_CHANNEL, Capability.ISSUE_INVITATION}
    assert set(GRANTS) == set(Capability)
    for cap in Capability:
        assert allows(Position.ADMINISTRATOR, cap)
        assert allows(Position.MEMBER, cap) == (cap in floors)


def test_server_administrator_status_has_two_sources_and_needs_membership() -> None:
    assert is_server_administrator(is_member=True, position=Position.ADMINISTRATOR, instance_administrator=False)
    assert is_server_administrator(is_member=True, position=Position.MEMBER, instance_administrator=True)
    assert not is_server_administrator(is_member=True, position=Position.MEMBER, instance_administrator=False)
    assert not is_server_administrator(is_member=False, position=None, instance_administrator=True)  # ADM-6
    assert effective_position(is_member=True, position=Position.MEMBER, instance_administrator=True) == (
        Position.ADMINISTRATOR)
    assert effective_position(is_member=False, position=None, instance_administrator=True) is None
