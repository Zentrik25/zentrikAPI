from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.channels.whatsapp.domain.entities import (
    MessageDirection,
    MessageStatus,
    MessageType,
    WhatsAppConfig,
    WhatsAppConfigStatus,
    WhatsAppMessage,
)
from app.modules.channels.whatsapp.infrastructure.models import (
    WhatsAppConfigModel,
    WhatsAppMessageModel,
)


def _to_config(model: WhatsAppConfigModel) -> WhatsAppConfig:
    return WhatsAppConfig(
        id=model.id,
        tenant_id=model.tenant_id,
        waba_id=model.waba_id,
        phone_number_id=model.phone_number_id,
        display_phone_number=model.display_phone_number,
        business_id=model.business_id,
        access_token_encrypted=model.access_token_encrypted,
        status=WhatsAppConfigStatus(model.status),
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _to_message(model: WhatsAppMessageModel) -> WhatsAppMessage:
    return WhatsAppMessage(
        id=model.id,
        tenant_id=model.tenant_id,
        config_id=model.config_id,
        direction=MessageDirection(model.direction),
        status=MessageStatus(model.status),
        message_type=MessageType(model.message_type),
        wamid=model.wamid,
        from_phone=model.from_phone,
        to_phone=model.to_phone,
        text_body=model.text_body,
        raw_payload=model.raw_payload or {},
        error_code=model.error_code,
        error_message=model.error_message,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlWhatsAppConfigRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_workspace(
        self, workspace_id: uuid.UUID
    ) -> WhatsAppConfig | None:
        result = await self._session.execute(
            select(WhatsAppConfigModel).where(
                WhatsAppConfigModel.tenant_id == workspace_id
            )
        )
        model = result.scalar_one_or_none()
        return _to_config(model) if model else None

    async def find_by_phone_number_id(
        self, phone_number_id: str
    ) -> WhatsAppConfig | None:
        result = await self._session.execute(
            select(WhatsAppConfigModel).where(
                WhatsAppConfigModel.phone_number_id == phone_number_id
            )
        )
        model = result.scalar_one_or_none()
        return _to_config(model) if model else None

    async def save(self, config: WhatsAppConfig) -> WhatsAppConfig:
        model = WhatsAppConfigModel(
            id=config.id,
            tenant_id=config.tenant_id,
            waba_id=config.waba_id,
            phone_number_id=config.phone_number_id,
            display_phone_number=config.display_phone_number,
            business_id=config.business_id,
            access_token_encrypted=config.access_token_encrypted,
            status=config.status.value,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return _to_config(model)


class SqlWhatsAppMessageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_wamid(
        self, *, tenant_id: uuid.UUID, wamid: str
    ) -> WhatsAppMessage | None:
        result = await self._session.execute(
            select(WhatsAppMessageModel).where(
                WhatsAppMessageModel.tenant_id == tenant_id,
                WhatsAppMessageModel.wamid == wamid,
            )
        )
        model = result.scalar_one_or_none()
        return _to_message(model) if model else None

    async def find_tenant_by_wamid(self, wamid: str) -> uuid.UUID | None:
        result = await self._session.execute(
            select(WhatsAppMessageModel.tenant_id).where(
                WhatsAppMessageModel.wamid == wamid
            )
        )
        row = result.first()
        return row[0] if row is not None else None

    async def save_idempotent(
        self, message: WhatsAppMessage
    ) -> WhatsAppMessage | None:
        # Check-then-insert is racy under high concurrency, so we also
        # rely on the unique constraint as the authoritative guard.
        if message.wamid is not None:
            existing = await self.find_by_wamid(
                tenant_id=message.tenant_id, wamid=message.wamid
            )
            if existing is not None:
                return None

        model = WhatsAppMessageModel(
            id=message.id,
            tenant_id=message.tenant_id,
            config_id=message.config_id,
            direction=message.direction.value,
            status=message.status.value,
            message_type=message.message_type.value,
            wamid=message.wamid,
            from_phone=message.from_phone,
            to_phone=message.to_phone,
            text_body=message.text_body,
            raw_payload=message.raw_payload,
            error_code=message.error_code,
            error_message=message.error_message,
        )
        self._session.add(model)
        try:
            await self._session.flush()
        except IntegrityError:
            await self._session.rollback()
            return None
        await self._session.refresh(model)
        return _to_message(model)

    async def update_status_by_wamid(
        self,
        *,
        tenant_id: uuid.UUID,
        wamid: str,
        status: MessageStatus,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> bool:
        result = await self._session.execute(
            update(WhatsAppMessageModel)
            .where(
                WhatsAppMessageModel.tenant_id == tenant_id,
                WhatsAppMessageModel.wamid == wamid,
            )
            .values(
                status=status.value,
                error_code=error_code,
                error_message=error_message,
            )
        )
        await self._session.flush()
        return (result.rowcount or 0) > 0

    async def stamp_outbound_result(
        self,
        *,
        message_id: uuid.UUID,
        wamid: str | None,
        status: MessageStatus,
        raw_response: dict | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> WhatsAppMessage | None:
        values: dict = {"status": status.value}
        if wamid is not None:
            values["wamid"] = wamid
        if raw_response is not None:
            values["raw_payload"] = raw_response
        if error_code is not None:
            values["error_code"] = error_code
        if error_message is not None:
            values["error_message"] = error_message

        await self._session.execute(
            update(WhatsAppMessageModel)
            .where(WhatsAppMessageModel.id == message_id)
            .values(**values)
        )
        await self._session.flush()
        result = await self._session.execute(
            select(WhatsAppMessageModel).where(
                WhatsAppMessageModel.id == message_id
            )
        )
        model = result.scalar_one_or_none()
        return _to_message(model) if model else None
