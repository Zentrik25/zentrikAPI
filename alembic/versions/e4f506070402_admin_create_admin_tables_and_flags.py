"""admin: add platform admin fields to users, suspension to tenants, admin_actions, system_flags

Revision ID: e4f506070402
Revises: d3e4f5060301
Create Date: 2026-04-30 10:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e4f506070402"
down_revision: Union[str, None] = "d3e4f5060301"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── users: platform admin columns ──────────────────────────
    op.add_column(
        "users",
        sa.Column(
            "is_platform_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "is_super_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "is_banned",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "users",
        sa.Column("banned_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("banned_reason", sa.String(512), nullable=True),
    )

    # ── tenants: suspension metadata ───────────────────────────
    op.add_column(
        "tenants",
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tenants",
        sa.Column("suspended_reason", sa.String(512), nullable=True),
    )

    # ── admin_actions ──────────────────────────────────────────
    op.create_table(
        "admin_actions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "admin_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("target_type", sa.String(64), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_admin_actions_admin_user_id",
        "admin_actions",
        ["admin_user_id"],
    )
    op.create_index(
        "ix_admin_actions_action", "admin_actions", ["action"]
    )
    op.create_index(
        "ix_admin_actions_target_type", "admin_actions", ["target_type"]
    )
    op.create_index(
        "ix_admin_actions_target_id", "admin_actions", ["target_id"]
    )

    # ── system_flags ───────────────────────────────────────────
    op.create_table(
        "system_flags",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("key", sa.String(128), unique=True, index=True, nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "updated_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # ── Default system flags ───────────────────────────────────
    flags_table = sa.table(
        "system_flags",
        sa.column("id", sa.Uuid),
        sa.column("key", sa.String),
        sa.column("value", postgresql.JSONB),
        sa.column("description", sa.Text),
        sa.column("created_at", sa.DateTime),
        sa.column("updated_at", sa.DateTime),
    )

    import uuid
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    defaults = [
        {
            "id": uuid.uuid4(),
            "key": "ai_enabled",
            "value": {"enabled": True},
            "description": "Master toggle for AI reply generation across all workspaces",
            "created_at": now,
            "updated_at": now,
        },
        {
            "id": uuid.uuid4(),
            "key": "webhook_processing_enabled",
            "value": {"enabled": True},
            "description": "Master toggle for inbound WhatsApp webhook processing",
            "created_at": now,
            "updated_at": now,
        },
        {
            "id": uuid.uuid4(),
            "key": "registration_enabled",
            "value": {"enabled": True},
            "description": "Master toggle for new user registration",
            "created_at": now,
            "updated_at": now,
        },
        {
            "id": uuid.uuid4(),
            "key": "maintenance_mode",
            "value": {"enabled": False, "message": ""},
            "description": "When enabled, all public endpoints return 503",
            "created_at": now,
            "updated_at": now,
        },
    ]
    op.bulk_insert(flags_table, defaults)


def downgrade() -> None:
    op.drop_table("system_flags")
    op.drop_index("ix_admin_actions_target_id", table_name="admin_actions")
    op.drop_index("ix_admin_actions_target_type", table_name="admin_actions")
    op.drop_index("ix_admin_actions_action", table_name="admin_actions")
    op.drop_index(
        "ix_admin_actions_admin_user_id", table_name="admin_actions"
    )
    op.drop_table("admin_actions")

    op.drop_column("tenants", "suspended_reason")
    op.drop_column("tenants", "suspended_at")

    op.drop_column("users", "banned_reason")
    op.drop_column("users", "banned_at")
    op.drop_column("users", "is_banned")
    op.drop_column("users", "is_super_admin")
    op.drop_column("users", "is_platform_admin")
