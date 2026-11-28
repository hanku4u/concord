"""The database's ledger anchor and the deployment-state row (ADR 0021; `06` P53, P55).

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

EXPANDED_IN_RELEASE = None
IRREVERSIBLE_RELEASE_NOTE = None


def upgrade() -> None:
    op.create_table(
        "ledger_anchor",
        sa.Column("id", sa.SmallInteger, primary_key=True),
        sa.Column("sequence", sa.BigInteger, nullable=True),
        sa.Column("digest", sa.Text, nullable=True),
        sa.CheckConstraint("id = 1", name="ledger_anchor_single_row"),
        sa.CheckConstraint("(sequence IS NULL) = (digest IS NULL)", name="ledger_anchor_pair"),
    )
    op.execute("INSERT INTO ledger_anchor (id, sequence, digest) VALUES (1, NULL, NULL)")
    op.create_table(
        "deployment_state",
        sa.Column("id", sa.SmallInteger, primary_key=True),
        sa.Column("restore_in_progress", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.CheckConstraint("id = 1", name="deployment_state_single_row"),
    )
    op.execute("INSERT INTO deployment_state (id) VALUES (1)")


def downgrade() -> None:
    raise NotImplementedError("Concord migrations are forward-only")
