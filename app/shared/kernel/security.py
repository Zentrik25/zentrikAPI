from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
import uuid as _uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from jose import JWTError, jwt

from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import ServiceUnavailableException, UnauthorizedException

# -- Key derivation -----------------------------------------------------------
# Derives per-purpose signing keys from the JWT master key so that a stolen
# password-reset JWT cannot be used as an access token even if the type claim
# check is accidentally skipped.


def _derive_signing_key(purpose: str) -> str:
    return hmac.new(
        settings.jwt_effective_key.encode(),
        purpose.encode(),
        hashlib.sha256,
    ).hexdigest()


def _access_key() -> str:
    return _derive_signing_key("access")


def _refresh_key() -> str:
    return _derive_signing_key("refresh")


def _password_reset_key() -> str:
    return _derive_signing_key("password_reset")


def _email_verify_key() -> str:
    return _derive_signing_key("email_verify")


# -- Password hashing ---------------------------------------------------------


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# -- JWT creation -------------------------------------------------------------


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
        "iat": int(time.time()),
        "jti": str(_uuid.uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, _access_key(), algorithm=settings.jwt_algorithm)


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
        "iat": int(time.time()),
        "jti": str(_uuid.uuid4()),
    }
    if family_id:
        payload["family_id"] = family_id
    return jwt.encode(payload, _refresh_key(), algorithm=settings.jwt_algorithm)


def create_password_reset_token(subject: str) -> str:
    expire = datetime.now(UTC) + timedelta(
        minutes=settings.password_reset_token_expire_minutes
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "type": "password_reset",
        "iat": int(time.time()),
        "jti": str(_uuid.uuid4()),
    }
    return jwt.encode(payload, _password_reset_key(), algorithm=settings.jwt_algorithm)


def create_email_verify_token(subject: str) -> str:
    expire = datetime.now(UTC) + timedelta(
        minutes=settings.email_verification_token_expire_minutes
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "type": "email_verify",
        "iat": int(time.time()),
        "jti": str(_uuid.uuid4()),
    }
    return jwt.encode(payload, _email_verify_key(), algorithm=settings.jwt_algorithm)


# -- JWT decoding -------------------------------------------------------------


def _key_for_type(token_type: str) -> str:
    match token_type:
        case "access":
            return _access_key()
        case "refresh":
            return _refresh_key()
        case "password_reset":
            return _password_reset_key()
        case "email_verify":
            return _email_verify_key()
        case _:
            raise UnauthorizedException(f"Unknown token type: {token_type}")


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    """Decode and validate a JWT using the key derived for expected_type.

    Cryptographically enforces token purpose — a refresh token cannot
    be decoded as an access token even if the type claim is forged,
    because each purpose uses a distinct derived signing key.
    """
    key = _key_for_type(expected_type)
    try:
        claims = jwt.decode(token, key, algorithms=[settings.jwt_algorithm])
    except JWTError:
        raise UnauthorizedException("Invalid or expired token")
    if claims.get("type") != expected_type:
        raise UnauthorizedException("Token type mismatch")
    return claims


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
