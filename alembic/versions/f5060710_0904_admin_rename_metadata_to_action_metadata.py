"""admin: rename metadata column to action_metadata

Revision ID: f5060710_0904
Revises: f506070f_0903
Create Date: 2026-05-02 14:00:00.000000

Rename admin_actions.metadata → admin_actions.action_metadata.
"metadata" is a reserved word in PostgreSQL and conflicts with
SQLAlchemy's MetaData attribute.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "f5060710_0904"
down_revision: Union[str, None] = "f506070f_0903"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "admin_actions",
        "metadata",
        new_column_name="action_metadata",
    )


def downgrade() -> None:
    op.alter_column(
        "admin_actions",
        "action_metadata",
        new_column_name="metadata",
    )
