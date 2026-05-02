from __future__ import annotations

from starlette.responses import Response

from app.shared.kernel.config import settings


def set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
) -> None:
    """Set access_token and refresh_token as HttpOnly cookies on the response."""
    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=settings.access_token_expire_minutes * 60,
        path="/api/v1",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )


def clear_auth_cookies(response: Response) -> None:
    """Remove auth cookies by setting them to expire immediately."""
    response.delete_cookie(key="access_token", path="/api/v1")
    response.delete_cookie(key="refresh_token", path="/api/v1")
