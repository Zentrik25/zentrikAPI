from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agents.api.schemas import (
    AgentListResponse,
    AgentResponse,
    CreateAgentRequest,
    UpdateAgentRequest,
)
from app.modules.agents.application.commands.update_agent import UNSET
from app.modules.agents.application.services.agent_app_service import AgentAppService
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.responses import success_response

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_agent(
    body: CreateAgentRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AgentAppService(db)
    agent = await svc.create_agent(
        workspace_id=body.workspace_id,
        actor_user_id=user_id,
        name=body.name,
        tone=body.tone,
        business_description=body.business_description,
        fallback_message=body.fallback_message,
        handoff_message=body.handoff_message,
        response_style=body.response_style,
        escalation_keywords=body.escalation_keywords,
        allowed_topics=body.allowed_topics,
        blocked_topics=body.blocked_topics,
        business_hours_start=body.business_hours_start,
        business_hours_end=body.business_hours_end,
        business_hours_timezone=body.business_hours_timezone,
        provider=body.provider,
        model=body.model,
        temperature=body.temperature,
        max_tokens=body.max_tokens,
        auto_reply_enabled=body.auto_reply_enabled,
    )
    return success_response(
        message="Agent created",
        data={"agent": AgentResponse.model_validate(agent).model_dump(mode="json")},
    )


@router.get("")
async def list_agents(
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AgentAppService(db)
    agents = await svc.list_agents(
        workspace_id=workspace_id, actor_user_id=user_id
    )
    return success_response(
        message="Agents retrieved",
        data=AgentListResponse(
            items=[AgentResponse.model_validate(a) for a in agents]
        ).model_dump(mode="json"),
    )


@router.get("/{agent_id}")
async def get_agent(
    agent_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AgentAppService(db)
    agent = await svc.get_agent(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        agent_id=agent_id,
    )
    return success_response(
        message="Agent retrieved",
        data={"agent": AgentResponse.model_validate(agent).model_dump(mode="json")},
    )


@router.patch("/{agent_id}")
async def update_agent(
    agent_id: uuid.UUID,
    body: UpdateAgentRequest,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AgentAppService(db)
    fields = body.model_dump(exclude_unset=True)
    agent = await svc.update_agent(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        agent_id=agent_id,
        name=fields.get("name"),
        status=fields.get("status"),
        tone=fields["tone"] if "tone" in fields else UNSET,
        business_description=(
            fields["business_description"] if "business_description" in fields else UNSET
        ),
        fallback_message=fields.get("fallback_message"),
        handoff_message=fields.get("handoff_message"),
        response_style=fields.get("response_style"),
        escalation_keywords=fields.get("escalation_keywords"),
        allowed_topics=fields.get("allowed_topics"),
        blocked_topics=fields.get("blocked_topics"),
        business_hours_start=(
            fields["business_hours_start"] if "business_hours_start" in fields else UNSET
        ),
        business_hours_end=(
            fields["business_hours_end"] if "business_hours_end" in fields else UNSET
        ),
        business_hours_timezone=fields.get("business_hours_timezone"),
        provider=fields.get("provider"),
        model=fields.get("model"),
        temperature=fields.get("temperature"),
        max_tokens=fields.get("max_tokens"),
        auto_reply_enabled=fields.get("auto_reply_enabled"),
    )
    return success_response(
        message="Agent updated",
        data={"agent": AgentResponse.model_validate(agent).model_dump(mode="json")},
    )


@router.delete("/{agent_id}", status_code=status.HTTP_200_OK)
async def delete_agent(
    agent_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AgentAppService(db)
    agent = await svc.delete_agent(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        agent_id=agent_id,
    )
    return success_response(
        message="Agent deleted",
        data={"agent": AgentResponse.model_validate(agent).model_dump(mode="json")},
    )
