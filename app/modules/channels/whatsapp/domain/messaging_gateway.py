from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class WhatsAppGatewayError(Exception):
    """Raised when the WhatsApp messaging adapter cannot deliver a message."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


@dataclass(frozen=True)
class SendTextResult:
    wamid: str
    raw_response: dict


class WhatsAppMessagingGateway(Protocol):
    """Boundary between this module's send pipeline and the Meta Cloud API."""

    async def send_text(
        self,
        *,
        access_token: str,
        phone_number_id: str,
        to_phone: str,
        body: str,
    ) -> SendTextResult: ...
