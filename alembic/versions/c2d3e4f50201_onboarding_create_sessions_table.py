"""onboarding: create onboarding_sessions table

Revision ID: c2d3e4f50201
Revises: b1c2d3e4f501
Create Date: 2026-04-29 14:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c2d3e4f50201"
down_revision: Union[str, None] = "b1c2d3e4f501"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "onboarding_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "initiated_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("state", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("state_token", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("waba_id", sa.String(64), nullable=True),
        sa.Column("business_id", sa.String(64), nullable=True),
        sa.Column("phone_number_id", sa.String(64), nullable=True),
        sa.Column("access_token_encrypted", sa.String(2048), nullable=True),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("error_message", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("state_token", name="uq_onboarding_sessions_state_token"),
    )
    op.create_index(
        "ix_onboarding_sessions_tenant_id",
        "onboarding_sessions",
        ["tenant_id"],
    )
    op.create_index(
        "ix_onboarding_sessions_initiated_by_user_id",
        "onboarding_sessions",
        ["initiated_by_user_id"],
    )
    op.create_index(
        "ix_onboarding_sessions_state",
        "onboarding_sessions",
        ["state"],
    )
    op.create_index(
        "ix_onboarding_sessions_state_token",
        "onboarding_sessions",
        ["state_token"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_onboarding_sessions_state_token",
        table_name="onboarding_sessions",
    )
    op.drop_index(
        "ix_onboarding_sessions_state", table_name="onboarding_sessions"
    )
    op.drop_index(
        "ix_onboarding_sessions_initiated_by_user_id",
        table_name="onboarding_sessions",
    )
    op.drop_index(
        "ix_onboarding_sessions_tenant_id",
        table_name="onboarding_sessions",
    )
    op.drop_table("onboarding_sessions")
