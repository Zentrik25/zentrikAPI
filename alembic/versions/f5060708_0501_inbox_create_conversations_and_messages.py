"""inbox: create conversations and inbox_messages tables

Revision ID: f5060708_0501
Revises: e4f506070402
Create Date: 2026-04-30 12:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f5060708_0501"
down_revision: Union[str, None] = "e4f506070402"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "channel",
            sa.String(32),
            nullable=False,
            server_default="whatsapp",
        ),
        sa.Column("customer_phone", sa.String(32), nullable=False),
        sa.Column("business_phone", sa.String(32), nullable=True),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="open",
        ),
        sa.Column(
            "bot_paused",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "last_message_at", sa.DateTime(timezone=True), nullable=True
        ),
        sa.Column("last_message_preview", sa.String(280), nullable=True),
        sa.Column("last_message_direction", sa.String(16), nullable=True),
        sa.Column(
            "assigned_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "tenant_id",
            "channel",
            "customer_phone",
            name="uq_conversations_tenant_channel_phone",
        ),
    )
    op.create_index(
        "ix_conversations_tenant_id", "conversations", ["tenant_id"]
    )
    op.create_index("ix_conversations_status", "conversations", ["status"])
    op.create_index(
        "ix_conversations_assigned_user_id",
        "conversations",
        ["assigned_user_id"],
    )
    op.create_index(
        "ix_conversations_tenant_status_last_msg",
        "conversations",
        ["tenant_id", "status", "last_message_at"],
    )

    op.create_table(
        "inbox_messages",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "channel",
            sa.String(32),
            nullable=False,
            server_default="whatsapp",
        ),
        sa.Column(
            "direction",
            sa.String(16),
            nullable=False,
            server_default="inbound",
        ),
        sa.Column(
            "status",
            sa.String(16),
            nullable=False,
            server_default="received",
        ),
        sa.Column(
            "message_type",
            sa.String(32),
            nullable=False,
            server_default="text",
        ),
        sa.Column("channel_message_id", sa.String(128), nullable=True),
        sa.Column("from_phone", sa.String(32), nullable=True),
        sa.Column("to_phone", sa.String(32), nullable=True),
        sa.Column("text_body", sa.Text(), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("error_message", sa.String(512), nullable=True),
        sa.Column(
            "sent_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "tenant_id",
            "channel",
            "channel_message_id",
            name="uq_inbox_messages_tenant_channel_msgid",
        ),
    )
    op.create_index(
        "ix_inbox_messages_tenant_id", "inbox_messages", ["tenant_id"]
    )
    op.create_index(
        "ix_inbox_messages_conversation_id",
        "inbox_messages",
        ["conversation_id"],
    )
    op.create_index(
        "ix_inbox_messages_conversation_created",
        "inbox_messages",
        ["conversation_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_inbox_messages_conversation_created",
        table_name="inbox_messages",
    )
    op.drop_index(
        "ix_inbox_messages_conversation_id", table_name="inbox_messages"
    )
    op.drop_index(
        "ix_inbox_messages_tenant_id", table_name="inbox_messages"
    )
    op.drop_table("inbox_messages")

    op.drop_index(
        "ix_conversations_tenant_status_last_msg",
        table_name="conversations",
    )
    op.drop_index(
        "ix_conversations_assigned_user_id", table_name="conversations"
    )
    op.drop_index("ix_conversations_status", table_name="conversations")
    op.drop_index("ix_conversations_tenant_id", table_name="conversations")
    op.drop_table("conversations")
