from __future__ import annotations

import uuid

from app.modules.onboarding.domain.meta_gateway import (
    MetaIntegrationError,
    MetaPhoneNumberLink,
    MetaTokenExchangeResult,
)


class FakeMetaGateway:
    """Test double that returns successful fake Meta API responses.

    Unlike StubMetaGateway (which always fails), this returns deterministic
    fake data so integration tests can exercise the full onboarding flow.
    """

    def __init__(
        self,
        *,
        access_token: str | None = None,
        business_id: str | None = None,
        waba_id: str | None = None,
        phone_number_id: str | None = None,
        raise_on_exchange: MetaIntegrationError | None = None,
        raise_on_link: MetaIntegrationError | None = None,
        raise_on_subscribe: MetaIntegrationError | None = None,
    ) -> None:
        self._access_token = access_token or f"fake-access-token-{uuid.uuid4()}"
        self._business_id = business_id or str(uuid.uuid4())
        self._waba_id = waba_id or str(uuid.uuid4())
        self._phone_number_id = phone_number_id or str(uuid.uuid4())
        self._raise_on_exchange = raise_on_exchange
        self._raise_on_link = raise_on_link
        self._raise_on_subscribe = raise_on_subscribe

        self.exchange_calls: list[dict] = []
        self.link_calls: list[dict] = []
        self.subscribe_calls: list[dict] = []

    async def exchange_code(
        self, *, code: str, redirect_uri: str
    ) -> MetaTokenExchangeResult:
        self.exchange_calls.append({"code": code, "redirect_uri": redirect_uri})
        if self._raise_on_exchange:
            raise self._raise_on_exchange
        return MetaTokenExchangeResult(
            access_token=self._access_token,
            business_id=self._business_id,
            waba_id=self._waba_id,
            expires_in_seconds=3600,
        )

    async def link_phone_number(
        self, *, access_token: str, waba_id: str, phone_number_id: str
    ) -> MetaPhoneNumberLink:
        self.link_calls.append(
            {
                "access_token": access_token,
                "waba_id": waba_id,
                "phone_number_id": phone_number_id,
            }
        )
        if self._raise_on_link:
            raise self._raise_on_link
        return MetaPhoneNumberLink(
            phone_number_id=phone_number_id,
            display_phone_number="+1 234 567 8900",
        )

    async def subscribe_webhook(
        self, *, access_token: str, waba_id: str
    ) -> None:
        self.subscribe_calls.append(
            {"access_token": access_token, "waba_id": waba_id}
        )
        if self._raise_on_subscribe:
            raise self._raise_on_subscribe
