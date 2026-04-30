"""whatsapp: create whatsapp_configs and whatsapp_messages tables

Revision ID: d3e4f5060301
Revises: c2d3e4f50201
Create Date: 2026-04-29 14:30:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d3e4f5060301"
down_revision: Union[str, None] = "c2d3e4f50201"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_configs",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("waba_id", sa.String(64), nullable=False),
        sa.Column("phone_number_id", sa.String(64), nullable=False),
        sa.Column("display_phone_number", sa.String(32), nullable=True),
        sa.Column("business_id", sa.String(64), nullable=True),
        sa.Column("access_token_encrypted", sa.String(2048), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", name="uq_whatsapp_configs_tenant_id"),
        sa.UniqueConstraint(
            "phone_number_id", name="uq_whatsapp_configs_phone_number_id"
        ),
    )
    op.create_index(
        "ix_whatsapp_configs_tenant_id",
        "whatsapp_configs",
        ["tenant_id"],
    )
    op.create_index(
        "ix_whatsapp_configs_phone_number_id",
        "whatsapp_configs",
        ["phone_number_id"],
    )

    op.create_table(
        "whatsapp_messages",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "config_id",
            sa.Uuid(),
            sa.ForeignKey("whatsapp_configs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("direction", sa.String(16), nullable=False),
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
        sa.Column("wamid", sa.String(128), nullable=True),
        sa.Column("from_phone", sa.String(32), nullable=True),
        sa.Column("to_phone", sa.String(32), nullable=True),
        sa.Column("text_body", sa.Text(), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("error_message", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "tenant_id", "wamid", name="uq_whatsapp_messages_tenant_wamid"
        ),
    )
    op.create_index(
        "ix_whatsapp_messages_tenant_id",
        "whatsapp_messages",
        ["tenant_id"],
    )
    op.create_index(
        "ix_whatsapp_messages_config_id",
        "whatsapp_messages",
        ["config_id"],
    )
    op.create_index(
        "ix_whatsapp_messages_wamid", "whatsapp_messages", ["wamid"]
    )
    op.create_index(
        "ix_whatsapp_messages_status", "whatsapp_messages", ["status"]
    )


def downgrade() -> None:
    op.drop_index("ix_whatsapp_messages_status", table_name="whatsapp_messages")
    op.drop_index("ix_whatsapp_messages_wamid", table_name="whatsapp_messages")
    op.drop_index("ix_whatsapp_messages_config_id", table_name="whatsapp_messages")
    op.drop_index("ix_whatsapp_messages_tenant_id", table_name="whatsapp_messages")
    op.drop_table("whatsapp_messages")

    op.drop_index(
        "ix_whatsapp_configs_phone_number_id", table_name="whatsapp_configs"
    )
    op.drop_index(
        "ix_whatsapp_configs_tenant_id", table_name="whatsapp_configs"
    )
    op.drop_table("whatsapp_configs")
