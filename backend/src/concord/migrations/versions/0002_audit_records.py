"""Audit records (AUD-2 to AUD-5; ADR 0020 A18e).

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Frozen copies of the vocabularies at this revision. A later migration that adds a word replaces the constraint;
# because that drops a constraint, it carries EXPANDED_IN_RELEASE or IRREVERSIBLE_RELEASE_NOTE for `migrate lint`.
ACTIONS = (
    "session_end_by_administrator", "dm_view_by_instance_administrator", "previous_version_view",
    "message_delete_by_administrator", "server_recovery", "own_password_change", "instance_administrator_grant",
    "instance_administrator_revoke", "password_reset_by_operator", "account_deactivate", "account_reactivate",
    "role_appoint", "role_demote", "member_remove", "private_channel_access_change", "channel_delete",
    "server_delete", "restore",
)
TARGET_TYPES = ("account", "session", "conversation", "message", "server", "channel", "restore")

EXPANDED_IN_RELEASE = None
IRREVERSIBLE_RELEASE_NOTE = None


def upgrade() -> None:
    op.create_table(
        "audit_records",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_kind", sa.Text, nullable=False),
        sa.Column("actor_id", sa.Text, nullable=True),
        sa.Column("action", sa.Text, nullable=False),
        sa.Column("target_type", sa.Text, nullable=False),
        sa.Column("target_id", sa.Text, nullable=False),
        sa.Column("server_id", sa.Text, nullable=True),
        sa.Column("outcome", sa.Text, nullable=False),
        sa.CheckConstraint("actor_kind IN ('account', 'operator')", name="audit_actor_kind"),
        sa.CheckConstraint("outcome IN ('succeeded', 'denied')", name="audit_outcome"),
        sa.CheckConstraint("(actor_kind = 'operator') = (actor_id IS NULL)", name="audit_actor_id"),
        # The vocabulary and identifier rules of concord.audit, repeated for any raw insert (AUD-2).
        sa.CheckConstraint(f"action IN ({', '.join(repr(a) for a in ACTIONS)})", name="audit_action"),
        sa.CheckConstraint(f"target_type IN ({', '.join(repr(t) for t in TARGET_TYPES)})", name="audit_target_type"),
        sa.CheckConstraint(
            "target_id ~ '^[A-Za-z0-9_-]{22}$' AND (actor_id IS NULL OR actor_id ~ '^[A-Za-z0-9_-]{22}$')"
            " AND (server_id IS NULL OR server_id ~ '^[A-Za-z0-9_-]{22}$')",
            name="audit_identifiers",
        ),
    )
    op.create_index("audit_records_occurred_at", "audit_records", ["occurred_at", "id"])


def downgrade() -> None:
    raise NotImplementedError("Concord migrations are forward-only")
