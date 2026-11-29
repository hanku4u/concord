"""Operator one-time passwords and password-change-required sessions (`02` P38; ADR 0020 A9a; ADR 0021). Expand only.

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

EXPANDED_IN_RELEASE = None
IRREVERSIBLE_RELEASE_NOTE = None


def upgrade() -> None:
    # A one-time password authenticates at most one sign-in; it stays the current password for the change until it
    # expires (P38).
    op.add_column("credentials", sa.Column("one_time_spent", sa.Boolean, nullable=False, server_default=sa.false()))
    op.add_column("sessions", sa.Column("password_change_required", sa.Boolean, nullable=False,
                                        server_default=sa.false()))
    op.create_check_constraint("credentials_one_time_expires", "credentials", "NOT one_time OR expires_at IS NOT NULL")


def downgrade() -> None:
    raise NotImplementedError("Concord migrations are forward-only")
