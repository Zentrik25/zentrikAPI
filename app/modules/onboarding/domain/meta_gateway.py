from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class MetaIntegrationError(Exception):
    """Raised when the Meta gateway fails or is not yet wired up."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


@dataclass(frozen=True)
class MetaTokenExchangeResult:
    access_token: str
    business_id: str
    waba_id: str
    expires_in_seconds: int


@dataclass(frozen=True)
class MetaPhoneNumberLink:
    phone_number_id: str
    display_phone_number: str | None


class MetaGateway(Protocol):
    """Boundary between the onboarding domain and the Meta Cloud API.

    The production adapter will implement these methods against
    https://graph.facebook.com/. The shipped stub raises
    MetaIntegrationError so the onboarding flow cannot silently succeed
    against fake data.
    """

    async def exchange_code(
        self, *, code: str, redirect_uri: str
    ) -> MetaTokenExchangeResult: ...

    async def link_phone_number(
        self, *, access_token: str, waba_id: str, phone_number_id: str
    ) -> MetaPhoneNumberLink: ...

    async def subscribe_webhook(
        self, *, access_token: str, waba_id: str
    ) -> None: ...
