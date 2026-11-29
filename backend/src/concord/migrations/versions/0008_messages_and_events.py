"""Streams, the event log, conversations, messages, and previous versions (`04` stages 1 and 2; RT-1 to RT-4, MSG-1
to MSG-4, DM-1; ADR 0020 M1a, M2a, Q12a, Q12b, Q13e, R6e). Expand only.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

EXPANDED_IN_RELEASE = None
IRREVERSIBLE_RELEASE_NOTE = None

ID = r"^[A-Za-z0-9_-]{22}$"
KINDS = "('channel', 'conversation', 'server', 'account')"


def upgrade() -> None:
    # D1: one counter row per stream, locked FOR UPDATE until the writing transaction ends, so a lower counter always
    # committed first; a rollback restores the counter, so no hole is left (`04` P5).
    op.create_table(
        "streams",
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("last_sequence", sa.BigInteger, nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("kind", "id"),
        sa.CheckConstraint(f"kind IN {KINDS}", name="streams_kind"),
    )
    # The event log (P2): immutable after commit, never a message archive, no body (RT-4).
    op.create_table(
        "events",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("instance", sa.Text, nullable=False),
        sa.Column("stream_kind", sa.Text, nullable=False),
        sa.Column("stream_id", sa.Text, nullable=False),
        sa.Column("stream_sequence", sa.BigInteger, nullable=False),
        sa.Column("event_type", sa.Text, nullable=False),
        sa.Column("event_version", sa.SmallInteger, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_account_id", sa.Text, nullable=True),
        sa.Column("subject", JSONB, nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        sa.UniqueConstraint("stream_kind", "stream_id", "stream_sequence", name="events_stream_order"),
        sa.CheckConstraint(f"stream_kind IN {KINDS}", name="events_stream_kind"),
        sa.CheckConstraint(f"id ~ '{ID}'", name="events_id_form"),
    )
    op.create_index("events_occurred", "events", ["occurred_at"])
    # One conversation per pair, a self-conversation included (Q12a, Q12b): the pair is stored ordered.
    op.create_table(
        "conversations",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("instance", sa.Text, sa.ForeignKey("instance.identity"), nullable=False),
        sa.Column("account_low", sa.Text, sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("account_high", sa.Text, sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("account_low", "account_high", name="conversations_pair"),
        sa.CheckConstraint("account_low COLLATE \"C\" <= account_high COLLATE \"C\"", name="conversations_pair_order"),
        sa.CheckConstraint(f"id ~ '{ID}'", name="conversations_id_form"),
    )
    op.create_index("conversations_high", "conversations", ["account_high"])
    # A message lives in exactly one channel or one conversation (P1a). A deleted message keeps a content-free
    # tombstone row (author, time, deleter kind; M4a); its body and versions are removed (MSG-4).
    op.create_table(
        "messages",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("channel_id", sa.Text, sa.ForeignKey("channels.id", ondelete="CASCADE"), nullable=True),
        sa.Column("conversation_id", sa.Text, sa.ForeignKey("conversations.id"), nullable=True),
        sa.Column("author_account_id", sa.Text, sa.ForeignKey("accounts.id"), nullable=True),
        sa.Column("body", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stream_sequence", sa.BigInteger, nullable=False),  # its creation counter (P5)
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleter_kind", sa.Text, nullable=True),
        sa.CheckConstraint("(channel_id IS NULL) <> (conversation_id IS NULL)", name="messages_one_container"),
        sa.CheckConstraint("(deleted_at IS NULL) = (body IS NOT NULL)", name="messages_tombstone"),
        sa.CheckConstraint("deleter_kind IS NULL OR deleter_kind IN ('author', 'administrator', 'tagging_user')",
                           name="messages_deleter_kind"),
        sa.CheckConstraint("(deleted_at IS NULL) = (deleter_kind IS NULL)", name="messages_deleter_pair"),
        sa.CheckConstraint("char_length(body) <= 4000", name="messages_body_length"),  # Q14a
        sa.CheckConstraint(f"id ~ '{ID}'", name="messages_id_form"),
    )
    op.create_index("messages_channel_order", "messages", ["channel_id", "stream_sequence"])
    op.create_index("messages_conversation_order", "messages", ["conversation_id", "stream_sequence"])
    # Previous versions (MSG-2, MSG-3): each row is the text an edit replaced, and when it was replaced.
    op.create_table(
        "message_versions",
        sa.Column("message_id", sa.Text, sa.ForeignKey("messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("replaced_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("message_id", "version"),
    )
    # The DM-access notice acknowledgement (R6e), required before the account's first DM send.
    op.add_column("accounts", sa.Column("dm_notice_acknowledged_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    raise NotImplementedError("Concord migrations are forward-only")
