"""agents: add provider column

Revision ID: f506070b_0801
Revises: f506070a_0701
Create Date: 2026-05-01 18:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f506070b_0801"
down_revision: Union[str, None] = "f506070a_0701"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "agents",
        sa.Column(
            "provider",
            sa.String(32),
            nullable=False,
            server_default="openai",
        ),
    )


def downgrade() -> None:
    op.drop_column("agents", "provider")
