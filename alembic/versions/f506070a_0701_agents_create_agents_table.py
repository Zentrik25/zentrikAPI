"""agents: create agents table

Revision ID: f506070a_0701
Revises: f5060709_0601
Create Date: 2026-05-01 16:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f506070a_0701"
down_revision: Union[str, None] = "f5060709_0601"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            index=True,
            server_default="active",
        ),
        sa.Column(
            "is_default",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("tone", sa.String(64), nullable=True),
        sa.Column("business_description", sa.Text(), nullable=True),
        sa.Column("fallback_message", sa.String(1000), nullable=False),
        sa.Column("handoff_message", sa.String(1000), nullable=False),
        sa.Column(
            "response_style",
            sa.String(32),
            nullable=False,
            server_default="friendly",
        ),
        sa.Column(
            "escalation_keywords",
            sa.JSON(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "allowed_topics",
            sa.JSON(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "blocked_topics",
            sa.JSON(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("business_hours_start", sa.Time(), nullable=True),
        sa.Column("business_hours_end", sa.Time(), nullable=True),
        sa.Column(
            "business_hours_timezone",
            sa.String(64),
            nullable=False,
            server_default="UTC",
        ),
        sa.Column(
            "model",
            sa.String(64),
            nullable=False,
            server_default="gpt-4o-mini",
        ),
        sa.Column(
            "temperature",
            sa.Float(),
            nullable=False,
            server_default="0.3",
        ),
        sa.Column(
            "max_tokens",
            sa.Integer(),
            nullable=False,
            server_default="1024",
        ),
        sa.Column(
            "auto_reply_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", name="uq_agents_tenant_id"),
    )


def downgrade() -> None:
    op.drop_table("agents")
