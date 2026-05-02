from __future__ import annotations

import logging

import httpx

from app.shared.kernel.config import settings

_logger = logging.getLogger(__name__)

SENDGRID_API_URL = "https://api.sendgrid.com/v3/mail/send"


async def _post_mail(payload: dict) -> bool:
    """Post a mail payload to SendGrid. Returns True on success, False on failure."""
    if not settings.sendgrid_api_key:
        _logger.warning("SendGrid API key not configured; skipping email send")
        return False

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
                "SendGrid returned %s: %s", resp.status_code, resp.text[:300]
            )
            return False
    except httpx.HTTPError as exc:
        _logger.warning("SendGrid request failed: %s", exc)
        return False


async def send_email(to: str, subject: str, html_body: str) -> bool:
    """Send a single transactional email via SendGrid."""
    payload = {
        "personalizations": [{"to": [{"email": to}]}],
        "from": {"email": settings.from_email},
        "subject": subject,
        "content": [{"type": "text/html", "value": html_body}],
    }
    return await _post_mail(payload)


async def send_verification_email(to: str, verification_url: str) -> bool:
    """Send an email verification link."""
    html = (
        "<h2>Verify your email</h2>"
        f"<p>Click the link below to verify your email address:</p>"
        f'<p><a href="{verification_url}">Verify Email</a></p>'
        "<p>If you did not create this account, ignore this email.</p>"
    )
    return await send_email(to, "Verify your email address", html)


async def send_password_reset_email(to: str, reset_url: str) -> bool:
    """Send a password reset link."""
    html = (
        "<h2>Reset your password</h2>"
        f"<p>Click the link below to reset your password:</p>"
        f'<p><a href="{reset_url}">Reset Password</a></p>'
        "<p>If you did not request this, ignore this email.</p>"
    )
    return await send_email(to, "Reset your password", html)
