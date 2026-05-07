from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenants.api.schemas import (
    CreateWorkspaceRequest,
    DeleteWorkspaceRequest,
    UpdateWorkspaceRequest,
    WorkspaceResponse,
)
from app.modules.tenants.application.services.workspace_app_service import (
    WorkspaceAppService,
)
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.responses import success_response

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_workspace(
    body: CreateWorkspaceRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = WorkspaceAppService(db)
    workspace = await svc.create_workspace(
        owner_user_id=user_id,
        name=body.name,
        slug=body.slug,
    )
    return success_response(
        message="Workspace created",
        data={"workspace": WorkspaceResponse.model_validate(workspace)},
    )


@router.get("/me")
async def list_my_workspaces(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = WorkspaceAppService(db)
    workspaces = await svc.list_my_workspaces(user_id)
    return success_response(
        message="Workspaces retrieved",
        data={
            "workspaces": [
                WorkspaceResponse.model_validate(ws) for ws in workspaces
            ],
        },
    )


@router.get("/{workspace_id}")
async def get_workspace(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = WorkspaceAppService(db)
    workspace = await svc.get_workspace(
        workspace_id=workspace_id,
        actor_user_id=user_id,
    )
    return success_response(
        message="Workspace retrieved",
        data={"workspace": WorkspaceResponse.model_validate(workspace)},
    )


@router.patch("/{workspace_id}")
async def update_workspace(
    workspace_id: uuid.UUID,
    body: UpdateWorkspaceRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = WorkspaceAppService(db)
    workspace = await svc.update_workspace(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        name=body.name,
        slug=body.slug,
        status=body.status,
    )
    return success_response(
        message="Workspace updated",
        data={"workspace": WorkspaceResponse.model_validate(workspace)},
    )


@router.delete("/{workspace_id}", status_code=status.HTTP_200_OK)
async def delete_workspace(
    workspace_id: uuid.UUID,
    body: DeleteWorkspaceRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = WorkspaceAppService(db)
    workspace = await svc.delete_workspace(
        workspace_id=workspace_id,
        actor_user_id=user_id,
        confirm_name=body.confirm_name,
    )
    return success_response(
        message="Workspace deleted",
        data={"workspace": WorkspaceResponse.model_validate(workspace)},
    )
