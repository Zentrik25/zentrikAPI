from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.api.schemas import (
    CreateKnowledgeRequest,
    KnowledgeListResponse,
    KnowledgeRelevantResponse,
    KnowledgeResponse,
    PaginationMeta,
    UpdateKnowledgeRequest,
)
from app.modules.knowledge.application.services.knowledge_app_service import (
    KnowledgeAppService,
)
from app.modules.knowledge.domain.entities import KnowledgeType
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.responses import success_response

router = APIRouter(prefix="/knowledge", tags=["Knowledge"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_knowledge(
    body: CreateKnowledgeRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = KnowledgeAppService(db)
    entry = await svc.create_entry(
        workspace_id=body.workspace_id,
        actor_user_id=user_id,
        title=body.title,
        content=body.content,
        knowledge_type=body.knowledge_type,
    )
    return success_response(
        message="Knowledge entry created",
        data={"knowledge": KnowledgeResponse.model_validate(entry)},
    )


@router.get("/relevant")
async def get_relevant_knowledge(
    workspace_id: uuid.UUID = Query(...),
    q: str = Query(..., min_length=1, description="Search query for keyword matching"),
    limit: int = Query(default=5, ge=1, le=20),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = KnowledgeAppService(db)
    entries = await svc.get_relevant(workspace_id=workspace_id, query=q, limit=limit, actor_user_id=user_id)
    return success_response(
        message="Relevant knowledge retrieved",
        data=KnowledgeRelevantResponse(
            items=[KnowledgeResponse.model_validate(e) for e in entries],
            query=q,
        ).model_dump(mode="json"),
    )


@router.get("/{knowledge_id}")
async def get_knowledge(
    knowledge_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = KnowledgeAppService(db)
    entry = await svc.get_entry(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        entry_id=knowledge_id,
    )
    return success_response(
        message="Knowledge entry retrieved",
        data={"knowledge": KnowledgeResponse.model_validate(entry)},
    )


@router.get("")
async def list_knowledge(
    workspace_id: uuid.UUID = Query(...),
    knowledge_type: KnowledgeType | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = KnowledgeAppService(db)
    entries, total = await svc.list_entries(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        knowledge_type=knowledge_type,
        limit=limit,
        offset=offset,
    )
    return success_response(
        message="Knowledge entries retrieved",
        data=KnowledgeListResponse(
            items=[KnowledgeResponse.model_validate(e) for e in entries],
            meta=PaginationMeta(total=total, limit=limit, offset=offset),
        ).model_dump(mode="json"),
    )


@router.patch("/{knowledge_id}")
async def update_knowledge(
    knowledge_id: uuid.UUID,
    body: UpdateKnowledgeRequest,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = KnowledgeAppService(db)
    entry = await svc.update_entry(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        entry_id=knowledge_id,
        title=body.title,
        content=body.content,
        knowledge_type=body.knowledge_type,
    )
    return success_response(
        message="Knowledge entry updated",
        data={"knowledge": KnowledgeResponse.model_validate(entry)},
    )


@router.delete("/{knowledge_id}")
async def delete_knowledge(
    knowledge_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = KnowledgeAppService(db)
    entry = await svc.archive_entry(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        entry_id=knowledge_id,
    )
    return success_response(
        message="Knowledge entry archived",
        data={"knowledge": KnowledgeResponse.model_validate(entry)},
    )
