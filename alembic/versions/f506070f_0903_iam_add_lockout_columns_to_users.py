"""iam: add failed_login_attempts and locked_until to users

Revision ID: f506070f_0903
Revises: f506070e_0902
Create Date: 2026-05-02 13:00:00.000000

Adds progressive account lockout columns:
- failed_login_attempts: counter incremented on each failed password check
- locked_until: if set and in the future, the account is temporarily locked
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f506070f_0903"
down_revision: Union[str, None] = "f506070e_0902"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "failed_login_attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "locked_until",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_attempts")
