"""encrypt existing WhatsApp access tokens

Revision ID: 007b15b13d92
Revises: a1b2c3d4e501
Create Date: 2026-05-01 10:06:34.946210

Encrypts plaintext access tokens in whatsapp_configs and onboarding_sessions
using AES-256-GCM. Skips rows that are NULL or already encrypted (detected by
attempting decryption first). If WHATSAPP_TOKEN_ENCRYPTION_KEY is not
configured, this migration is a safe no-op — tokens remain as-is.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.shared.kernel.security import decrypt_token, encrypt_token

revision: str = "007b15b13d92"
down_revision: Union[str, None] = "a1b2c3d4e501"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_TABLES = ("whatsapp_configs", "onboarding_sessions")


def _migrate(encrypt: bool) -> None:
    conn = op.get_bind()

    for table in _TABLES:
        rows = conn.execute(
            sa.text(
                f"SELECT id, access_token_encrypted FROM {table} "
                "WHERE access_token_encrypted IS NOT NULL"
            )
        ).fetchall()

        for row in rows:
            token = row[1]
            if encrypt:
                # Skip if already encrypted (decryption succeeds)
                try:
                    decrypt_token(token)
                    continue
                except Exception:
                    pass
                new_value = encrypt_token(token)
            else:
                try:
                    new_value = decrypt_token(token)
                except Exception:
                    continue

            conn.execute(
                sa.text(
                    f"UPDATE {table} SET access_token_encrypted = :val "
                    "WHERE id = :id"
                ),
                {"val": new_value, "id": row[0]},
            )


def upgrade() -> None:
    _migrate(encrypt=True)


def downgrade() -> None:
    _migrate(encrypt=False)
