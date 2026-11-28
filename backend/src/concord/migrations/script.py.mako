"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}
"""

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}

# A destructive change (drop, rename, type change, truncate, delete) must follow expand-and-contract (ADR 0020 O4c):
# either name the earlier release whose expand step this contracts, or, for a single-release irreversible change, the
# release-note reference that requires a pre-upgrade backup. `concord migrate lint` enforces this.
EXPANDED_IN_RELEASE = None
IRREVERSIBLE_RELEASE_NOTE = None


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    # Forward-only: rollback is a restore (OPS-3; `06` P31).
    raise NotImplementedError("Concord migrations are forward-only")
