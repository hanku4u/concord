"""The server role ladder and its evaluator (ADM-1 to ADM-4; ADR 0020 R1a, R1c, R1d, R3a, R6a).

Exactly two positions, Member below Administrator. A capability is granted at one position, and a check at a
position passes when the capability is granted at that position or any lower one, whether or not anyone holds the
lower position. Every member holds exactly one position, the ladder cannot be edited, and there are no overrides.
Anything not granted is denied.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import IntEnum, StrEnum


class Position(IntEnum):
    MEMBER = 0
    ADMINISTRATOR = 1


class Capability(StrEnum):
    # Membership floors (SRV-3, SRV-4, SRV-10; ADR 0020 R1a). The other floors are not ladder grants: sending in a
    # private channel follows visibility (SRV-5), and editing or deleting one's own message follows authorship (MSG-1).
    VIEW_NON_PRIVATE_CHANNELS = "view_non_private_channels"
    SEND_IN_NON_PRIVATE_CHANNELS = "send_in_non_private_channels"
    CREATE_CHANNEL = "create_channel"
    ISSUE_INVITATION = "issue_invitation"
    # Server-administrator powers (ADM-4) and the ADR 0020 R1a additions.
    APPOINT_ADMINISTRATOR = "appoint_administrator"
    DEMOTE_ADMINISTRATOR = "demote_administrator"
    REMOVE_MEMBER = "remove_member"
    SEE_EVERY_PRIVATE_CHANNEL = "see_every_private_channel"
    MANAGE_PRIVATE_CHANNEL_MEMBERS = "manage_private_channel_members"
    VIEW_PREVIOUS_VERSIONS = "view_previous_versions"
    DELETE_OTHERS_MESSAGES = "delete_others_messages"
    RENAME_SERVER = "rename_server"
    DELETE_SERVER = "delete_server"
    RENAME_ANY_CHANNEL = "rename_any_channel"
    DELETE_ANY_CHANNEL = "delete_any_channel"
    REVOKE_ANY_INVITATION = "revoke_any_invitation"
    LIST_INVITATIONS = "list_invitations"
    MANAGE_AGENTS = "manage_agents"
    READ_SERVER_AGENT_RUN_RECORDS = "read_server_agent_run_records"  # AGT-17


GRANTS: Mapping[Capability, Position] = {
    Capability.VIEW_NON_PRIVATE_CHANNELS: Position.MEMBER,
    Capability.SEND_IN_NON_PRIVATE_CHANNELS: Position.MEMBER,
    Capability.CREATE_CHANNEL: Position.MEMBER,
    Capability.ISSUE_INVITATION: Position.MEMBER,
    **{cap: Position.ADMINISTRATOR for cap in Capability if cap not in {
        Capability.VIEW_NON_PRIVATE_CHANNELS, Capability.SEND_IN_NON_PRIVATE_CHANNELS, Capability.CREATE_CHANNEL,
        Capability.ISSUE_INVITATION}},
}


def allows(position: Position | None, capability: str, grants: Mapping[str, Position] | None = None) -> bool:
    """Whether ``position`` passes ``capability``. ``None`` (no membership) and ungranted capabilities deny."""
    table = GRANTS if grants is None else grants
    granted_at = table.get(capability)  # type: ignore[call-overload]
    if position is None or granted_at is None:
        return False
    return position >= granted_at


def is_server_administrator(*, is_member: bool, position: Position | None, instance_administrator: bool) -> bool:
    """ADM-3 and ADM-6: a current member holding Administrator, or a current member with instance authority.

    A non-member is never a server administrator, whatever authority it holds elsewhere.
    """
    if not is_member:
        return False
    return position == Position.ADMINISTRATOR or instance_administrator


def effective_position(*, is_member: bool, position: Position | None, instance_administrator: bool
                       ) -> Position | None:
    """The position checks resolve against: a member instance administrator acts at Administrator (ADM-6)."""
    if not is_member:
        return None
    if instance_administrator:
        return Position.ADMINISTRATOR
    return position
