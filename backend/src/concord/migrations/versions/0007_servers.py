"""Servers, memberships, channels, private-channel grants, and invitations (`01` stage 1; ID-1, ID-4, SRV-1 to
SRV-14, ADM-1, ADM-2). Expand only.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

EXPANDED_IN_RELEASE = None
IRREVERSIBLE_RELEASE_NOTE = None

ID = r"^[A-Za-z0-9_-]{22}$"


def upgrade() -> None:
    op.create_table(
        "servers",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("instance", sa.Text, sa.ForeignKey("instance.identity"), nullable=False),
        sa.Column("name", sa.Text, nullable=False),  # NFC, trimmed, no control or format characters (Q5a)
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"id ~ '{ID}'", name="servers_id_form"),
        sa.CheckConstraint("char_length(name) BETWEEN 1 AND 100", name="servers_name_length"),
    )
    # One membership per account and server (ID-4); exactly one ladder position at all times (Q11g).
    op.create_table(
        "memberships",
        sa.Column("server_id", sa.Text, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("account_id", sa.Text, sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("position", sa.Text, nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("server_id", "account_id"),
        sa.CheckConstraint("position IN ('member', 'administrator')", name="memberships_position"),
    )
    op.create_index("memberships_account", "memberships", ["account_id"])
    op.create_table(
        "channels",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("server_id", sa.Text, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text, nullable=False),  # a–z 0–9 - _, 1–80, folded (Q9a)
        sa.Column("private", sa.Boolean, nullable=False),  # no operation changes it (R4i)
        # The channel's creator, private or not (Q9c; `03` R4). The foreign key to the creator's membership clears it
        # when that membership ends, so a creator who departs and rejoins regains nothing (SRV-8; Q10a–c).
        sa.Column("creator_account_id", sa.Text, nullable=True),
        # A private channel's creator whose access an administrator revoked (SRV-7; Q10d).
        sa.Column("creator_access_revoked", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"id ~ '{ID}'", name="channels_id_form"),
        sa.CheckConstraint("name ~ '^[a-z0-9_-]{1,80}$'", name="channels_name_form"),
        sa.UniqueConstraint("server_id", "name", name="channels_server_name"),
        sa.UniqueConstraint("id", "server_id", name="channels_id_server"),
        sa.ForeignKeyConstraint(["server_id", "creator_account_id"],
                                ["memberships.server_id", "memberships.account_id"],
                                name="channels_creator_membership", ondelete="SET NULL (creator_account_id)"),
    )
    # Members explicitly added to a private channel (SRV-5, SRV-6). Tied to the member's membership, so a departure
    # by leaving, removal, or account deletion clears every grant in the same statement (SRV-8; R4e; Q15b).
    op.create_table(
        "channel_grants",
        sa.Column("channel_id", sa.Text, nullable=False),
        sa.Column("server_id", sa.Text, nullable=False),
        sa.Column("account_id", sa.Text, nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("channel_id", "account_id"),
        sa.ForeignKeyConstraint(["channel_id", "server_id"], ["channels.id", "channels.server_id"],
                                name="channel_grants_channel", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["server_id", "account_id"], ["memberships.server_id", "memberships.account_id"],
                                name="channel_grants_membership", ondelete="CASCADE"),
    )
    op.create_index("channel_grants_member", "channel_grants", ["server_id", "account_id"])
    # An invitation is accepted, revoked, or neither. SRV-14's departure invalidation sets `revoked_at` in the
    # departure's transaction, so a departed issuer who rejoins brings no code back (acceptance reports
    # `InvitationRevoked`; delegated, DOC-2).
    op.create_table(
        "invitations",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("server_id", sa.Text, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("issuer_account_id", sa.Text, sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("code_digest", sa.LargeBinary, nullable=False, unique=True),  # SHA-256 of the code (SRV-12)
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_by", sa.Text, sa.ForeignKey("accounts.id"), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(f"id ~ '{ID}'", name="invitations_id_form"),
        sa.CheckConstraint("octet_length(code_digest) = 32", name="invitations_digest_length"),
        sa.CheckConstraint("(accepted_by IS NULL) = (accepted_at IS NULL)", name="invitations_acceptance_pair"),
        sa.CheckConstraint("accepted_at IS NULL OR revoked_at IS NULL", name="invitations_one_end"),
        sa.CheckConstraint("expires_at = created_at + interval '24 hours'", name="invitations_lifetime"),  # SRV-11
    )
    op.create_index("invitations_server", "invitations", ["server_id"])
    op.create_index("invitations_issuer", "invitations", ["issuer_account_id", "server_id"])

def downgrade() -> None:
    raise NotImplementedError("Concord migrations are forward-only")
