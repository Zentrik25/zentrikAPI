from __future__ import annotations

import base64
import hashlib
import os
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from jose import JWTError, jwt

from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import ServiceUnavailableException, UnauthorizedException


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(
    subject: str,
    extra_claims: dict[str, Any] | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    expire = datetime.now(UTC) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(
    subject: str,
    expires_delta: timedelta | None = None,
    family_id: str | None = None,
) -> str:
    expire = datetime.now(UTC) + (
        expires_delta or timedelta(days=settings.refresh_token_expire_days)
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "type": "refresh",
    }
    if family_id:
        payload["family_id"] = family_id
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise UnauthorizedException("Invalid or expired token") from exc


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_hashed_token(token: str, hashed: str) -> bool:
    return hash_token(token) == hashed


# -- Token encryption (AES-256-GCM) ------------------------------------------


def _derive_key() -> bytes:
    raw = settings.whatsapp_token_encryption_key
    if not raw:
        raise ServiceUnavailableException(
            "WHATSAPP_TOKEN_ENCRYPTION_KEY is not configured. "
            "WhatsApp integration requires this key to be set."
        )
    return hashlib.sha256(raw.encode("utf-8")).digest()


def encrypt_token(plain: str) -> str:
    """Encrypt a token using AES-256-GCM. Returns base64(nonce || ciphertext+tag)."""
    key = _derive_key()
    nonce = os.urandom(12)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plain.encode("utf-8"), None)
    return base64.urlsafe_b64encode(nonce + ciphertext).decode("utf-8")


def decrypt_token(ciphertext_b64: str) -> str:
    """Decrypt a token encrypted with encrypt_token()."""
    key = _derive_key()
    raw = base64.urlsafe_b64decode(ciphertext_b64.encode("utf-8"))
    nonce, encrypted = raw[:12], raw[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, encrypted, None).decode("utf-8")
