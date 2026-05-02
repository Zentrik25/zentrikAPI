from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.api.schemas import (
    CompleteOnboardingRequest,
    MetaOAuthUrlResponse,
    OnboardingSessionResponse,
    OnboardingStatusResponse,
    StartOnboardingRequest,
)
from app.modules.onboarding.application.services.onboarding_app_service import (
    OnboardingAppService,
)
from app.modules.onboarding.domain.meta_gateway import MetaGateway
from app.modules.onboarding.infrastructure.http_meta_gateway import HttpMetaGateway
from app.modules.onboarding.infrastructure.stub_meta_gateway import StubMetaGateway
from app.modules.onboarding.infrastructure.workspace_lookup import SqlWorkspaceLookup
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.errors import forbidden, not_found
from app.shared.api.responses import success_response
from app.shared.clients.meta import build_oauth_url
from app.shared.kernel.config import settings

router = APIRouter(prefix="/onboarding", tags=["Onboarding"])

_gateway: MetaGateway | None = None


def _resolve_gateway() -> MetaGateway:
    global _gateway
    if _gateway is None:
        if settings.meta_app_id and settings.meta_app_secret and settings.whatsapp_config_id:
            _gateway = HttpMetaGateway()
        else:
            _gateway = StubMetaGateway()
    return _gateway


async def get_meta_gateway() -> MetaGateway:
    return _resolve_gateway()


@router.post("/start", status_code=status.HTTP_201_CREATED)
async def start_onboarding(
    body: StartOnboardingRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
    meta: MetaGateway = Depends(get_meta_gateway),
):
    svc = OnboardingAppService(db, meta_gateway=meta)
    session = await svc.start(
        workspace_id=body.workspace_id, actor_user_id=user_id
    )
    oauth_url: str | None = None
    if body.redirect_uri and settings.meta_app_id:
        try:
            oauth_url = build_oauth_url(
                state_token=session.state_token, redirect_uri=body.redirect_uri,
            )
        except Exception:
            oauth_url = None
    return success_response(
        message="Onboarding started",
        data={
            "session": OnboardingSessionResponse.model_validate(session),
            "meta_oauth_url": oauth_url,
        },
    )


@router.post("/callback")
async def complete_onboarding(
    body: CompleteOnboardingRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
    meta: MetaGateway = Depends(get_meta_gateway),
):
    svc = OnboardingAppService(db, meta_gateway=meta)
    session = await svc.complete(
        state_token=body.state_token,
        code=body.code,
        redirect_uri=body.redirect_uri,
        phone_number_id=body.phone_number_id,
        actor_user_id=user_id,
    )
    return success_response(
        message="Onboarding callback processed",
        data={
            "session": OnboardingSessionResponse.model_validate(session),
        },
    )


@router.get("/status")
async def get_onboarding_status(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
    meta: MetaGateway = Depends(get_meta_gateway),
):
    svc = OnboardingAppService(db, meta_gateway=meta)
    session = await svc.status(
        workspace_id=workspace_id, actor_user_id=user_id
    )
    if session is None:
        raise not_found("No onboarding session for this workspace")
    return success_response(
        message="Onboarding status retrieved",
        data={
            "session": OnboardingStatusResponse.model_validate(session),
        },
    )


# TODO: Deprecate and remove this endpoint. POST /start already returns the
# meta_oauth_url in its response when redirect_uri is provided, making this
# endpoint redundant. It is kept for now to avoid breaking existing
# integrations — schedule removal for a future sprint.
@router.get("/meta-oauth-url")
async def get_meta_oauth_url(
    workspace_id: uuid.UUID = Query(...),
    state_token: str = Query(..., min_length=10, max_length=128),
    redirect_uri: str = Query(..., min_length=1, max_length=512),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    workspace_lookup = SqlWorkspaceLookup(db)
    workspace = await workspace_lookup.find(workspace_id)
    if workspace is None:
        raise not_found("Workspace not found")
    if workspace.owner_user_id != user_id:
        raise forbidden("Only the workspace owner can generate an OAuth URL")

    try:
        url = build_oauth_url(state_token=state_token, redirect_uri=redirect_uri)
    except Exception:
        raise not_found("Meta OAuth is not configured")
    return success_response(
        message="Meta OAuth URL generated",
        data=MetaOAuthUrlResponse(url=url).model_dump(),
    )
