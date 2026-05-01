from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inbox.api.schemas import (
    ConversationListResponse,
    ConversationResponse,
    MessageListResponse,
    MessageResponse,
    PaginationMeta,
    UpdateBotPausedRequest,
    UpdateConversationStatusRequest,
)
from app.modules.inbox.application.services.inbox_app_service import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    InboxAppService,
)
from app.modules.inbox.domain.entities import ConversationStatus
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.responses import success_response

router = APIRouter(prefix="/inbox", tags=["Inbox"])


@router.get("/conversations")
async def list_conversations(
    workspace_id: uuid.UUID = Query(...),
    status: ConversationStatus | None = Query(default=None),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = InboxAppService(db)
    items, total = await svc.list_conversations(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    payload = ConversationListResponse(
        items=[ConversationResponse.model_validate(c) for c in items],
        meta=PaginationMeta(total=total, limit=limit, offset=offset),
    )
    return success_response(
        message="Conversations retrieved",
        data=payload.model_dump(mode="json"),
    )


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = InboxAppService(db)
    conversation = await svc.get_conversation(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        conversation_id=conversation_id,
    )
    return success_response(
        message="Conversation retrieved",
        data={
            "conversation": ConversationResponse.model_validate(
                conversation
            ).model_dump(mode="json"),
        },
    )


@router.get("/conversations/{conversation_id}/messages")
async def list_conversation_messages(
    conversation_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = InboxAppService(db)
    items, total = await svc.list_messages(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        conversation_id=conversation_id,
        limit=limit,
        offset=offset,
    )
    payload = MessageListResponse(
        items=[MessageResponse.model_validate(m) for m in items],
        meta=PaginationMeta(total=total, limit=limit, offset=offset),
    )
    return success_response(
        message="Messages retrieved",
        data=payload.model_dump(mode="json"),
    )


@router.patch("/conversations/{conversation_id}/status")
async def update_conversation_status(
    conversation_id: uuid.UUID,
    body: UpdateConversationStatusRequest,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = InboxAppService(db)
    conversation = await svc.update_status(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        conversation_id=conversation_id,
        status=body.status,
    )
    return success_response(
        message="Conversation status updated",
        data={
            "conversation": ConversationResponse.model_validate(
                conversation
            ).model_dump(mode="json"),
        },
    )


@router.patch("/conversations/{conversation_id}/bot-paused")
async def update_conversation_bot_paused(
    conversation_id: uuid.UUID,
    body: UpdateBotPausedRequest,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = InboxAppService(db)
    conversation = await svc.set_bot_paused(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        conversation_id=conversation_id,
        bot_paused=body.bot_paused,
    )
    return success_response(
        message="Bot pause flag updated",
        data={
            "conversation": ConversationResponse.model_validate(
                conversation
            ).model_dump(mode="json"),
        },
    )
