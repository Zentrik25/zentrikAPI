from __future__ import annotations

from app.modules.onboarding.domain.meta_gateway import (
    MetaIntegrationError,
    MetaPhoneNumberLink,
    MetaTokenExchangeResult,
)


class StubMetaGateway:
    """Default Meta gateway shipped before the real adapter is wired in.

    Every method raises `MetaIntegrationError` so onboarding cannot silently
    appear to succeed against fake data. The real adapter lives outside the
    domain (e.g. `infrastructure/http_meta_gateway.py`) and is selected via
    DI in the application service.
    """

    async def exchange_code(
        self, *, code: str, redirect_uri: str
    ) -> MetaTokenExchangeResult:
        raise MetaIntegrationError(
            code="meta_not_configured",
            message=(
                "Meta gateway is not configured. Wire a real adapter that "
                "implements MetaGateway before completing onboarding."
            ),
        )

    async def link_phone_number(
        self, *, access_token: str, waba_id: str, phone_number_id: str
    ) -> MetaPhoneNumberLink:
        raise MetaIntegrationError(
            code="meta_not_configured",
            message="Meta gateway is not configured.",
        )

    async def subscribe_webhook(
        self, *, access_token: str, waba_id: str
    ) -> None:
        raise MetaIntegrationError(
            code="meta_not_configured",
            message="Meta gateway is not configured.",
        )
