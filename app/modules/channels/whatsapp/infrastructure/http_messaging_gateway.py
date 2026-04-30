from __future__ import annotations

from typing import Any

import httpx

from app.modules.channels.whatsapp.domain.messaging_gateway import (
    SendTextResult,
    WhatsAppGatewayError,
)

GRAPH_API_BASE = "https://graph.facebook.com/v22.0"
DEFAULT_TIMEOUT = 15.0


class HttpWhatsAppMessagingGateway:
    """Real Meta Cloud API adapter for outbound WhatsApp messages.

    Used in production. In tests, swap in a fake that records calls.
    """

    def __init__(
        self,
        *,
        base_url: str = GRAPH_API_BASE,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    async def send_text(
        self,
        *,
        access_token: str,
        phone_number_id: str,
        to_phone: str,
        body: str,
    ) -> SendTextResult:
        url = f"{self._base_url}/{phone_number_id}/messages"
        payload: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_phone,
            "type": "text",
            "text": {"preview_url": False, "body": body},
        }
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self._timeout)
            ) as client:
                resp = await client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise WhatsAppGatewayError(
                code="meta_unreachable",
                message=f"Meta API request failed: {exc!s}",
            ) from exc

        try:
            data = resp.json()
        except ValueError as exc:
            raise WhatsAppGatewayError(
                code="meta_invalid_response",
                message="Meta returned non-JSON response",
            ) from exc

        if resp.status_code >= 400:
            err = data.get("error") if isinstance(data, dict) else None
            err_dict = err if isinstance(err, dict) else {}
            raise WhatsAppGatewayError(
                code=str(err_dict.get("code") or "meta_api_error"),
                message=str(
                    err_dict.get("message") or f"Meta returned {resp.status_code}"
                ),
            )

        # Response shape: {"messages":[{"id":"wamid...."}], ...}
        messages = data.get("messages") if isinstance(data, dict) else None
        first = messages[0] if isinstance(messages, list) and messages else {}
        wamid = first.get("id") if isinstance(first, dict) else None
        if not isinstance(wamid, str):
            raise WhatsAppGatewayError(
                code="meta_missing_wamid",
                message="Meta response did not include a message id",
            )

        return SendTextResult(wamid=wamid, raw_response=data)
