"""whatsapp: allow disconnected configs to clear phone number

Revision ID: f5060711_0905
Revises: f5060710_0904
Create Date: 2026-05-02 19:30:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f5060711_0905"
down_revision: Union[str, None] = "f5060710_0904"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "whatsapp_configs",
        "phone_number_id",
        existing_type=sa.String(length=64),
        nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "whatsapp_configs",
        "phone_number_id",
        existing_type=sa.String(length=64),
        nullable=False,
    )
