from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inbox.application.commands.record_message import (
    RecordedMessage,
    RecordInboundCommand,
    RecordMessageHandler,
    RecordOutboundCommand,
)
from app.modules.inbox.domain.entities import (
    Conversation,
    ConversationStatus,
    Message,
)
from app.modules.inbox.domain.workspace_lookup import WorkspaceLookup
from app.modules.inbox.infrastructure.repository import (
    SqlConversationRepository,
    SqlMessageRepository,
)
from app.modules.inbox.infrastructure.workspace_lookup import SqlWorkspaceLookup
from app.shared.kernel.exceptions import (
    ForbiddenException,
    NotFoundException,
    ValidationException,
)

MAX_PAGE_SIZE = 200
DEFAULT_PAGE_SIZE = 50


def _validate_pagination(limit: int, offset: int) -> tuple[int, int]:
    if limit <= 0 or limit > MAX_PAGE_SIZE:
        raise ValidationException(
            f"limit must be between 1 and {MAX_PAGE_SIZE}"
        )
    if offset < 0:
        raise ValidationException("offset must be >= 0")
    return limit, offset


class InboxAppService:
    """Composition root for the inbox module.

    Wires the conversation/message repositories and exposes the use cases
    needed by the API layer and by upstream channel modules that need to
    record traffic into the inbox.
    """

    def __init__(
        self,
        session: AsyncSession,
        workspaces: WorkspaceLookup | None = None,
    ) -> None:
        self._conversations = SqlConversationRepository(session)
        self._messages = SqlMessageRepository(session)
        self._workspaces: WorkspaceLookup = (
            workspaces if workspaces is not None else SqlWorkspaceLookup(session)
        )
        self._recorder = RecordMessageHandler(
            self._conversations, self._messages
        )

    # ── Authorization ────────────────────────────────────────────

    async def _authorize_owner(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
    ) -> None:
        workspace = await self._workspaces.find(workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        if workspace.owner_user_id != actor_user_id:
            raise ForbiddenException(
                "Only the workspace owner can access this inbox"
            )

    # ── Workspace guard ──────────────────────────────────────────

    async def _check_workspace_active(
        self, workspace_id: uuid.UUID
    ) -> None:
        ws = await self._workspaces.find(workspace_id)
        if ws is None:
            raise NotFoundException("Workspace not found")
        if not ws.is_active:
            raise ValidationException(
                "Workspace is not active — messages cannot be recorded"
            )

    # ── Recording ────────────────────────────────────────────────

    async def record_inbound(
        self, cmd: RecordInboundCommand
    ) -> RecordedMessage:
        await self._check_workspace_active(cmd.tenant_id)
        return await self._recorder.record_inbound(cmd)

    async def record_outbound(
        self, cmd: RecordOutboundCommand
    ) -> RecordedMessage:
        await self._check_workspace_active(cmd.tenant_id)
        return await self._recorder.record_outbound(cmd)

    # ── Queries ──────────────────────────────────────────────────

    async def list_conversations(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        status: ConversationStatus | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> tuple[list[Conversation], int]:
        await self._authorize_owner(
            workspace_id=workspace_id, actor_user_id=actor_user_id
        )
        limit, offset = _validate_pagination(limit, offset)
        return await self._conversations.list_for_tenant(
            tenant_id=workspace_id,
            status=status,
            limit=limit,
            offset=offset,
        )

    async def get_conversation(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> Conversation:
        await self._authorize_owner(
            workspace_id=workspace_id, actor_user_id=actor_user_id
        )
        conversation = await self._conversations.find_by_id(
            tenant_id=workspace_id, conversation_id=conversation_id
        )
        if conversation is None:
            raise NotFoundException("Conversation not found")
        return conversation

    async def list_messages(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> tuple[list[Message], int]:
        # get_conversation handles authorization + tenant scoping +
        # 404 on a missing or cross-tenant id.
        await self.get_conversation(
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            conversation_id=conversation_id,
        )
        limit, offset = _validate_pagination(limit, offset)
        return await self._messages.list_for_conversation(
            tenant_id=workspace_id,
            conversation_id=conversation_id,
            limit=limit,
            offset=offset,
        )

    # ── Mutations ────────────────────────────────────────────────

    async def update_status(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        status: ConversationStatus,
    ) -> Conversation:
        await self._authorize_owner(
            workspace_id=workspace_id, actor_user_id=actor_user_id
        )
        updated = await self._conversations.update_status(
            tenant_id=workspace_id,
            conversation_id=conversation_id,
            status=status,
        )
        if updated is None:
            raise NotFoundException("Conversation not found")
        return updated

    async def set_bot_paused(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        bot_paused: bool,
    ) -> Conversation:
        await self._authorize_owner(
            workspace_id=workspace_id, actor_user_id=actor_user_id
        )
        updated = await self._conversations.set_bot_paused(
            tenant_id=workspace_id,
            conversation_id=conversation_id,
            bot_paused=bot_paused,
        )
        if updated is None:
            raise NotFoundException("Conversation not found")
        return updated
