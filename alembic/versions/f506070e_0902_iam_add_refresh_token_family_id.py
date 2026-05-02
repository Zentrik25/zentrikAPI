"""iam: add family_id to refresh_tokens for token theft detection

Revision ID: f506070e_0902
Revises: f506070d_0901
Create Date: 2026-05-02 12:00:00.000000

Adds a family_id UUID column to group tokens in a rotation chain.
Existing tokens each get a unique family_id. New tokens inherit the
family_id of the token they replace (or get a fresh one at login).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f506070e_0902"
down_revision: Union[str, None] = "f506070d_0901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "refresh_tokens",
        sa.Column("family_id", sa.Uuid(), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE refresh_tokens SET family_id = gen_random_uuid() WHERE family_id IS NULL"
        )
    )
    op.alter_column("refresh_tokens", "family_id", nullable=False)
    op.create_index(
        "ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_refresh_tokens_family_id", table_name="refresh_tokens")
    op.drop_column("refresh_tokens", "family_id")
