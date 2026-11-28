"""Instance, accounts, credentials, and sessions (`02` stage 1; AUTH-1 to AUTH-6, AUTH-13; ADR 0020 Q1a, Q2a).

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

EXPANDED_IN_RELEASE = None
IRREVERSIBLE_RELEASE_NOTE = None

ID = r"^[A-Za-z0-9_-]{22}$"


def upgrade() -> None:
    # One row, written by `concord setup`; its existence is "setup complete" (P31). The identity never changes (Q1a).
    op.create_table(
        "instance",
        sa.Column("id", sa.SmallInteger, primary_key=True),
        sa.Column("identity", sa.Text, nullable=False, unique=True),
        sa.Column("setup_completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("id = 1", name="instance_single_row"),
        sa.CheckConstraint(r"identity ~ '^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$'"
                           " AND length(identity) <= 253", name="instance_identity_form"),
    )
    op.create_table(
        "accounts",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("instance", sa.Text, sa.ForeignKey("instance.identity"), nullable=False),
        # Folded to lowercase before storage (Q2a); unique and never released for reuse (Q2c, Q15c).
        sa.Column("username", sa.Text, nullable=False, unique=True),
        sa.Column("display_name", sa.Text, nullable=True),  # cleared on deletion (Q15b)
        sa.Column("state", sa.Text, nullable=False, server_default="active"),
        sa.Column("restore_locked", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("instance_administrator", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"id ~ '{ID}'", name="accounts_id_form"),
        sa.CheckConstraint("username = lower(username)", name="accounts_username_folded"),
        sa.CheckConstraint("state IN ('active', 'deactivated', 'deleted')", name="accounts_state"),
    )
    op.create_table(
        "credentials",
        sa.Column("account_id", sa.Text, sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("hash", sa.Text, nullable=False),  # a PHC string (A7c); never the password
        sa.Column("one_time", sa.Boolean, nullable=False, server_default=sa.false()),  # operator reset (P38)
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("account_id", "kind"),
        sa.CheckConstraint("kind IN ('password')", name="credentials_kind"),
        sa.CheckConstraint(r"hash LIKE '$argon2id$%'", name="credentials_argon2id"),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.Text, primary_key=True),  # the row identifier the CSRF token is derived from (A1d)
        sa.Column("instance", sa.Text, sa.ForeignKey("instance.identity"), nullable=False),
        sa.Column("account_id", sa.Text, sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("credential_digest", sa.LargeBinary, nullable=False, unique=True),  # SHA-256 of it (A20b)
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_deadline", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"id ~ '{ID}'", name="sessions_id_form"),
        sa.CheckConstraint("octet_length(credential_digest) = 32", name="sessions_digest_length"),
    )
    op.create_index("sessions_account", "sessions", ["account_id"])


def downgrade() -> None:
    raise NotImplementedError("Concord migrations are forward-only")
