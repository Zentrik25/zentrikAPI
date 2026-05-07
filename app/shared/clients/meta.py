from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import httpx

from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import AppException

META_GRAPH_API_BASE = "https://graph.facebook.com/v22.0"
META_OAUTH_BASE = "https://www.facebook.com/v22.0/dialog/oauth"
DEFAULT_TIMEOUT = 30.0


class MetaAPIError(AppException):
    def __init__(self, message: str, *, error_code: str = "meta_api_error", status_code: int = 502) -> None:
        super().__init__(message, status_code=status_code, error_code=error_code)


async def _request(
    method: str,
    path: str,
    *,
    access_token: str | None = None,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    url = f"{META_GRAPH_API_BASE}{path}"
    if params is None:
        params = {}
    if access_token:
        params["access_token"] = access_token

    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout)) as client:
        resp = await client.request(method, url, params=params, json=json_body)
    data = resp.json()

    if resp.status_code >= 400:
        error_info = data.get("error", {})
        raise MetaAPIError(
            message=error_info.get("message", f"Meta API returned {resp.status_code}"),
            error_code=error_info.get("code", "meta_api_error"),
            status_code=502,
        )
    return data


async def exchange_code(*, code: str, redirect_uri: str) -> dict[str, Any]:
    """Exchange an OAuth authorization code for an access token.

    Returns: {"access_token": str, "expires_in": int}
    """
    if not settings.meta_app_id or not settings.meta_app_secret:
        raise MetaAPIError(
            "Meta App ID or App Secret not configured",
            error_code="meta_not_configured",
        )
    return await _request(
        "GET",
        "/oauth/access_token",
        params={
            "client_id": settings.meta_app_id,
            "client_secret": settings.meta_app_secret,
            "code": code,
            "redirect_uri": redirect_uri,
        },
    )


async def get_waba_info(*, access_token: str, waba_id: str) -> dict[str, Any]:
    """Retrieve WhatsApp Business Account metadata including business_id."""
    return await _request(
        "GET",
        f"/{waba_id}",
        access_token=access_token,
        params={"fields": "id,name,owner_business_id"},
    )


async def get_available_wabas(*, access_token: str) -> list[dict[str, Any]]:
    """Discover WhatsApp Business Accounts the user token has access to.

    Returns a list of dicts with keys: id, name, owner_business_id.
    """
    if not settings.meta_app_id:
        raise MetaAPIError(
            "META_APP_ID not configured",
            error_code="meta_not_configured",
        )
    data = await _request(
        "GET",
        f"/{settings.meta_app_id}/owned_whatsapp_business_accounts",
        access_token=access_token,
        params={"fields": "id,name,owner_business_id"},
    )
    return data.get("data", [])


async def get_phone_numbers(
    *, access_token: str, waba_id: str
) -> list[dict[str, Any]]:
    """List phone numbers registered to a WABA (already set up via embedded signup).

    Returns a list of dicts with keys: id, display_phone_number, verified_name.
    """
    data = await _request(
        "GET",
        f"/{waba_id}/phone_numbers",
        access_token=access_token,
        params={"fields": "id,display_phone_number,verified_name"},
    )
    return data.get("data", [])


async def subscribe_webhook(*, access_token: str, waba_id: str) -> dict[str, Any]:
    """Subscribe the app to WhatsApp webhooks for a WABA."""
    return await _request(
        "POST",
        f"/{waba_id}/subscribed_apps",
        access_token=access_token,
    )


async def revoke_access_token(*, access_token: str) -> dict[str, Any]:
    """Revoke this app's permissions for a Meta access token."""
    return await _request(
        "DELETE",
        "/me/permissions",
        access_token=access_token,
    )


def build_oauth_url(*, state_token: str, redirect_uri: str) -> str:
    """Build the Meta OAuth authorization URL for embedded signup.

    Requires META_APP_ID and WHATSAPP_CONFIG_ID in settings.
    """
    if not settings.meta_app_id:
        raise MetaAPIError(
            "META_APP_ID not configured",
            error_code="meta_not_configured",
        )
    params = {
        "client_id": settings.meta_app_id,
        "redirect_uri": redirect_uri,
        "state": state_token,
        "response_type": "code",
        "scope": "whatsapp_business_management,whatsapp_business_messaging",
    }
    if settings.whatsapp_config_id:
        params["config_id"] = settings.whatsapp_config_id
    return f"{META_OAUTH_BASE}?{urlencode(params)}"
