from __future__ import annotations

import hashlib
import hmac

_SIGNATURE_PREFIX = "sha256="


def verify_subscribe_challenge(
    *,
    mode: str | None,
    token: str | None,
    challenge: str | None,
    expected_token: str | None,
) -> str | None:
    """Validate Meta's GET /webhook subscription handshake.

    Returns the `challenge` string when mode == "subscribe" and `token`
    matches the configured verify token. Returns None on any mismatch
    so the caller can respond 403.
    """
    if not expected_token or not token or not challenge:
        return None
    if mode != "subscribe":
        return None
    if not hmac.compare_digest(token, expected_token):
        return None
    return challenge


def verify_signature(
    *,
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str | None,
) -> bool:
    """Verify Meta's `x-hub-signature-256` HMAC of the raw POST body.

    Returns False if anything is missing or doesn't match. Use a constant-
    time comparison to avoid timing attacks.
    """
    if not app_secret or not signature_header:
        return False
    if not signature_header.startswith(_SIGNATURE_PREFIX):
        return False

    expected_hex = signature_header[len(_SIGNATURE_PREFIX) :].strip()
    computed = hmac.new(
        app_secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(computed, expected_hex)


def compute_signature(*, raw_body: bytes, app_secret: str) -> str:
    """Helper used by tests to produce a valid signature header value."""
    digest = hmac.new(
        app_secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return f"{_SIGNATURE_PREFIX}{digest}"
