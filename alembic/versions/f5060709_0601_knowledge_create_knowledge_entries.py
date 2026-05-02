"""knowledge: create knowledge_entries table

Revision ID: f5060709_0601
Revises: 007b15b13d92
Create Date: 2026-05-01 14:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f5060709_0601"
down_revision: Union[str, None] = "007b15b13d92"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "knowledge_entries",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "knowledge_type",
            sa.String(32),
            nullable=False,
            index=True,
            server_default="general",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            index=True,
            server_default="active",
        ),
        sa.Column(
            "created_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_knowledge_entries_tenant_type_status",
        "knowledge_entries",
        ["tenant_id", "knowledge_type", "status"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_knowledge_entries_tenant_type_status",
        table_name="knowledge_entries",
    )
    op.drop_table("knowledge_entries")
