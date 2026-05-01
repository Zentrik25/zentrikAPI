from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inbox.domain.entities import (
    Conversation,
    ConversationChannel,
    ConversationStatus,
    Message,
    MessageDirection,
    MessageStatus,
    MessageType,
)
from app.modules.inbox.infrastructure.models import (
    ConversationModel,
    MessageModel,
)


def _to_conversation(model: ConversationModel) -> Conversation:
    return Conversation(
        id=model.id,
        tenant_id=model.tenant_id,
        channel=ConversationChannel(model.channel),
        customer_phone=model.customer_phone,
        business_phone=model.business_phone,
        status=ConversationStatus(model.status),
        bot_paused=bool(model.bot_paused),
        last_message_at=model.last_message_at,
        last_message_preview=model.last_message_preview,
        last_message_direction=(
            MessageDirection(model.last_message_direction)
            if model.last_message_direction
            else None
        ),
        assigned_user_id=model.assigned_user_id,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _to_message(model: MessageModel) -> Message:
    return Message(
        id=model.id,
        tenant_id=model.tenant_id,
        conversation_id=model.conversation_id,
        channel=ConversationChannel(model.channel),
        direction=MessageDirection(model.direction),
        status=MessageStatus(model.status),
        message_type=MessageType(model.message_type),
        channel_message_id=model.channel_message_id,
        from_phone=model.from_phone,
        to_phone=model.to_phone,
        text_body=model.text_body,
        raw_payload=model.raw_payload or {},
        error_code=model.error_code,
        error_message=model.error_message,
        sent_by_user_id=model.sent_by_user_id,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_id(
        self, *, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Conversation | None:
        result = await self._session.execute(
            select(ConversationModel).where(
                ConversationModel.tenant_id == tenant_id,
                ConversationModel.id == conversation_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_conversation(model) if model else None

    async def find_by_customer(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: ConversationChannel,
        customer_phone: str,
    ) -> Conversation | None:
        result = await self._session.execute(
            select(ConversationModel).where(
                ConversationModel.tenant_id == tenant_id,
                ConversationModel.channel == channel.value,
                ConversationModel.customer_phone == customer_phone,
            )
        )
        model = result.scalar_one_or_none()
        return _to_conversation(model) if model else None

    async def get_or_create(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: ConversationChannel,
        customer_phone: str,
        business_phone: str | None,
    ) -> Conversation:
        existing = await self.find_by_customer(
            tenant_id=tenant_id,
            channel=channel,
            customer_phone=customer_phone,
        )
        if existing is not None:
            return existing

        model = ConversationModel(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            channel=channel.value,
            customer_phone=customer_phone,
            business_phone=business_phone,
            status=ConversationStatus.OPEN.value,
            bot_paused=False,
        )
        self._session.add(model)
        try:
            await self._session.flush()
        except IntegrityError:
            # Another concurrent webhook beat us to it; re-fetch.
            await self._session.rollback()
            again = await self.find_by_customer(
                tenant_id=tenant_id,
                channel=channel,
                customer_phone=customer_phone,
            )
            if again is None:
                # Should be impossible — unique constraint just rejected
                # us, then the row vanished. Surface clearly.
                raise
            return again

        await self._session.refresh(model)
        return _to_conversation(model)

    async def list_for_tenant(
        self,
        *,
        tenant_id: uuid.UUID,
        status: ConversationStatus | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Conversation], int]:
        base = select(ConversationModel).where(
            ConversationModel.tenant_id == tenant_id
        )
        count_q = select(func.count()).select_from(ConversationModel).where(
            ConversationModel.tenant_id == tenant_id
        )
        if status is not None:
            base = base.where(ConversationModel.status == status.value)
            count_q = count_q.where(ConversationModel.status == status.value)

        total = (await self._session.execute(count_q)).scalar_one()

        result = await self._session.execute(
            base.order_by(
                ConversationModel.last_message_at.desc().nulls_last(),
                ConversationModel.created_at.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        rows = [_to_conversation(m) for m in result.scalars().all()]
        return rows, int(total)

    async def update_last_message(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        last_message_at: datetime,
        last_message_preview: str | None,
        last_message_direction: MessageDirection,
    ) -> Conversation | None:
        await self._session.execute(
            update(ConversationModel)
            .where(
                ConversationModel.tenant_id == tenant_id,
                ConversationModel.id == conversation_id,
            )
            .values(
                last_message_at=last_message_at,
                last_message_preview=last_message_preview,
                last_message_direction=last_message_direction.value,
            )
        )
        await self._session.flush()
        return await self.find_by_id(
            tenant_id=tenant_id, conversation_id=conversation_id
        )

    async def update_status(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        status: ConversationStatus,
    ) -> Conversation | None:
        result = await self._session.execute(
            update(ConversationModel)
            .where(
                ConversationModel.tenant_id == tenant_id,
                ConversationModel.id == conversation_id,
            )
            .values(status=status.value)
        )
        await self._session.flush()
        if (result.rowcount or 0) == 0:
            return None
        return await self.find_by_id(
            tenant_id=tenant_id, conversation_id=conversation_id
        )

    async def set_bot_paused(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        bot_paused: bool,
    ) -> Conversation | None:
        result = await self._session.execute(
            update(ConversationModel)
            .where(
                ConversationModel.tenant_id == tenant_id,
                ConversationModel.id == conversation_id,
            )
            .values(bot_paused=bot_paused)
        )
        await self._session.flush()
        if (result.rowcount or 0) == 0:
            return None
        return await self.find_by_id(
            tenant_id=tenant_id, conversation_id=conversation_id
        )


class SqlMessageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_idempotent(self, message: Message) -> Message | None:
        if message.channel_message_id is not None:
            existing = await self.find_by_channel_id(
                tenant_id=message.tenant_id,
                channel=message.channel,
                channel_message_id=message.channel_message_id,
            )
            if existing is not None:
                return None

        model = MessageModel(
            id=message.id,
            tenant_id=message.tenant_id,
            conversation_id=message.conversation_id,
            channel=message.channel.value,
            direction=message.direction.value,
            status=message.status.value,
            message_type=message.message_type.value,
            channel_message_id=message.channel_message_id,
            from_phone=message.from_phone,
            to_phone=message.to_phone,
            text_body=message.text_body,
            raw_payload=message.raw_payload,
            error_code=message.error_code,
            error_message=message.error_message,
            sent_by_user_id=message.sent_by_user_id,
        )
        self._session.add(model)
        try:
            await self._session.flush()
        except IntegrityError:
            await self._session.rollback()
            return None
        await self._session.refresh(model)
        return _to_message(model)

    async def list_for_conversation(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        limit: int,
        offset: int,
    ) -> tuple[list[Message], int]:
        count_q = (
            select(func.count())
            .select_from(MessageModel)
            .where(
                MessageModel.tenant_id == tenant_id,
                MessageModel.conversation_id == conversation_id,
            )
        )
        total = (await self._session.execute(count_q)).scalar_one()

        result = await self._session.execute(
            select(MessageModel)
            .where(
                MessageModel.tenant_id == tenant_id,
                MessageModel.conversation_id == conversation_id,
            )
            .order_by(MessageModel.created_at.asc(), MessageModel.id.asc())
            .limit(limit)
            .offset(offset)
        )
        rows = [_to_message(m) for m in result.scalars().all()]
        return rows, int(total)

    async def find_by_channel_id(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: ConversationChannel,
        channel_message_id: str,
    ) -> Message | None:
        result = await self._session.execute(
            select(MessageModel).where(
                MessageModel.tenant_id == tenant_id,
                MessageModel.channel == channel.value,
                MessageModel.channel_message_id == channel_message_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_message(model) if model else None

    async def update_status_by_channel_id(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: ConversationChannel,
        channel_message_id: str,
        status: MessageStatus,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> bool:
        values: dict = {"status": status.value}
        if error_code is not None:
            values["error_code"] = error_code
        if error_message is not None:
            values["error_message"] = error_message
        result = await self._session.execute(
            update(MessageModel)
            .where(
                MessageModel.tenant_id == tenant_id,
                MessageModel.channel == channel.value,
                MessageModel.channel_message_id == channel_message_id,
            )
            .values(**values)
        )
        await self._session.flush()
        return (result.rowcount or 0) > 0
