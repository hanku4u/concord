"""Baseline: the empty first-release schema.

Revision ID: 0001
Revises:
Create Date: 2026-11-28
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

IRREVERSIBLE_RELEASE_NOTE = None


def upgrade() -> None:
    # The runtime role gets no schema privileges here; concord.db.migrate grants data privileges after every run.
    op.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")


def downgrade() -> None:
    raise NotImplementedError("Concord migrations are forward-only")
