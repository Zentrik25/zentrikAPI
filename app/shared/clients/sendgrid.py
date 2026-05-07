from __future__ import annotations

import html as _html
import logging

import httpx

from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import ServiceUnavailableException

_logger = logging.getLogger(__name__)

SENDGRID_API_URL = "https://api.sendgrid.com/v3/mail/send"


def _redact_email(email: str) -> str:
    """Return the domain portion only — never log full email addresses."""
    if "@" in email:
        return email.split("@")[-1]
    return "[invalid]"


async def _post_mail(payload: dict) -> bool:
    """Post a mail payload to SendGrid. Returns True on success, False on failure."""
    if not settings.sendgrid_api_key:
        raise ServiceUnavailableException(
            "Email service is not configured. SENDGRID_API_KEY is required."
        )

    headers = {
        "Authorization": f"Bearer {settings.sendgrid_api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(SENDGRID_API_URL, json=payload, headers=headers)
            if resp.status_code in (200, 201, 202):
                return True
            _logger.warning(
                "sendgrid_non_success status=%s body=%s",
                resp.status_code,
                resp.text[:300],
            )
            return False
    except httpx.HTTPError as exc:
        _logger.warning("sendgrid_request_failed error=%s", exc)
        return False


async def send_email(to: str, subject: str, html_body: str) -> bool:
    """Send a single transactional email via SendGrid."""
    payload = {
        "personalizations": [{"to": [{"email": to}]}],
        "from": {"email": settings.from_email},
        "subject": subject,
        "content": [{"type": "text/html", "value": html_body}],
    }
    _logger.info("sendgrid_send domain=%s", _redact_email(to))
    return await _post_mail(payload)


async def send_verification_email(to: str, token: str) -> bool:
    """Send an email verification link.

    The token is placed in a URL path segment (not a query parameter) so that
    it does not appear in web server / proxy / CDN access logs.
    """
    safe_url = _html.escape(f"{settings.app_base_url}/verify-email/{token}")
    html = (
        "<h2>Verify your email</h2>"
        "<p>Click the link below to verify your email address:</p>"
        f'<p><a href="{safe_url}">Verify Email</a></p>'
        "<p>If you did not create this account, ignore this email.</p>"
    )
    return await send_email(to, "Verify your email address", html)


async def send_password_reset_email(to: str, token: str) -> bool:
    """Send a password reset link.

    The token is placed in a URL path segment (not a query parameter) so that
    it does not appear in web server / proxy / CDN access logs.
    """
    safe_url = _html.escape(f"{settings.app_base_url}/reset-password/{token}")
    html = (
        "<h2>Reset your password</h2>"
        "<p>Click the link below to reset your password:</p>"
        f'<p><a href="{safe_url}">Reset Password</a></p>'
        "<p>If you did not request this, ignore this email.</p>"
    )
    return await send_email(to, "Reset your password", html)
