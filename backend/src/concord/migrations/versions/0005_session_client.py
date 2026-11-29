"""A coarse client description for each session (`02` P44; ADR 0020 A6b). Expand only.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

EXPANDED_IN_RELEASE = None
IRREVERSIBLE_RELEASE_NOTE = None


def upgrade() -> None:
    # A browser family and operating system such as "Firefox on Linux", never the raw User-Agent.
    op.add_column("sessions", sa.Column("client", sa.Text, nullable=True))


def downgrade() -> None:
    raise NotImplementedError("Concord migrations are forward-only")
