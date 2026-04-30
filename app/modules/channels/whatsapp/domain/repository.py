from __future__ import annotations

import uuid
from typing import Protocol

from app.modules.channels.whatsapp.domain.entities import (
    MessageStatus,
    WhatsAppConfig,
    WhatsAppMessage,
)


class WhatsAppConfigRepository(Protocol):
    async def find_by_workspace(
        self, workspace_id: uuid.UUID
    ) -> WhatsAppConfig | None: ...

    async def find_by_phone_number_id(
        self, phone_number_id: str
    ) -> WhatsAppConfig | None: ...

    async def save(self, config: WhatsAppConfig) -> WhatsAppConfig: ...


class WhatsAppMessageRepository(Protocol):
    async def find_by_wamid(
        self, *, tenant_id: uuid.UUID, wamid: str
    ) -> WhatsAppMessage | None: ...

    async def find_tenant_by_wamid(
        self, wamid: str
    ) -> uuid.UUID | None:
        """Locate the owning tenant for a wamid.

        Status webhooks arrive without a tenant scope, but `wamid` is
        globally unique across Meta, so a single lookup is sufficient.
        """
        ...

    async def save_idempotent(
        self, message: WhatsAppMessage
    ) -> WhatsAppMessage | None:
        """Insert if (tenant_id, wamid) doesn't already exist.

        Returns the persisted entity, or None if a duplicate was detected
        (idempotent no-op).
        """
        ...

    async def update_status_by_wamid(
        self,
        *,
        tenant_id: uuid.UUID,
        wamid: str,
        status: MessageStatus,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> bool:
        """Returns True if a row was updated, False otherwise."""
        ...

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
        """Update an outbound message row by its primary key after the
        gateway call completes (success or failure). Returns the refreshed
        entity, or None if the row vanished.
        """
        ...
