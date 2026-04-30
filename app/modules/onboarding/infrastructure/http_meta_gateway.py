from __future__ import annotations

from app.modules.onboarding.domain.meta_gateway import (
    MetaIntegrationError,
    MetaPhoneNumberLink,
    MetaTokenExchangeResult,
)
from app.shared.clients import meta as meta_client


class HttpMetaGateway:
    """Production Meta gateway that calls the Meta Graph API via shared clients."""

    async def exchange_code(
        self, *, code: str, redirect_uri: str
    ) -> MetaTokenExchangeResult:
        try:
            token_data = await meta_client.exchange_code(
                code=code, redirect_uri=redirect_uri
            )
        except meta_client.MetaAPIError as exc:
            raise MetaIntegrationError(
                code=exc.error_code, message=exc.message
            ) from exc

        access_token = token_data["access_token"]
        expires_in = token_data.get("expires_in", 0)

        # Discover WABAs the user token has access to. For embedded signup
        # with a config_id, Meta pre-selects a WABA; we take the first one.
        waba_id = ""
        business_id = ""
        try:
            wabas = await meta_client.get_available_wabas(access_token=access_token)
            if wabas:
                first = wabas[0]
                waba_id = first["id"]
                business_id = first.get("owner_business_id", "")
        except meta_client.MetaAPIError:
            # WABA discovery is best-effort; the caller provides phone_number_id
            # which implies a known WABA.
            pass

        return MetaTokenExchangeResult(
            access_token=access_token,
            business_id=business_id,
            waba_id=waba_id,
            expires_in_seconds=expires_in,
        )

    async def link_phone_number(
        self, *, access_token: str, waba_id: str, phone_number_id: str
    ) -> MetaPhoneNumberLink:
        try:
            result = await meta_client.link_phone_number(
                access_token=access_token,
                waba_id=waba_id,
                phone_number_id=phone_number_id,
            )
        except meta_client.MetaAPIError as exc:
            raise MetaIntegrationError(
                code=exc.error_code, message=exc.message
            ) from exc

        display_number = result.get("display_phone_number")
        return MetaPhoneNumberLink(
            phone_number_id=result.get("id", phone_number_id),
            display_phone_number=display_number,
        )

    async def subscribe_webhook(
        self, *, access_token: str, waba_id: str
    ) -> None:
        try:
            await meta_client.subscribe_webhook(
                access_token=access_token, waba_id=waba_id
            )
        except meta_client.MetaAPIError as exc:
            raise MetaIntegrationError(
                code=exc.error_code, message=exc.message
            ) from exc
