from __future__ import annotations

import uuid

from sqlalchemy import delete as sql_delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenants.domain.entities import Workspace, WorkspaceStatus
from app.modules.tenants.infrastructure.models import WorkspaceModel


def _to_entity(model: WorkspaceModel) -> Workspace:
    return Workspace(
        id=model.id,
        name=model.name,
        slug=model.slug,
        owner_user_id=model.owner_user_id,
        status=WorkspaceStatus(model.status),
        suspended_at=model.suspended_at,
        suspended_reason=model.suspended_reason,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlWorkspaceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_id(self, workspace_id: uuid.UUID) -> Workspace | None:
        result = await self._session.execute(
            select(WorkspaceModel).where(WorkspaceModel.id == workspace_id)
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def find_by_id_and_owner(
        self, workspace_id: uuid.UUID, owner_user_id: uuid.UUID
    ) -> Workspace | None:
        result = await self._session.execute(
            select(WorkspaceModel).where(
                WorkspaceModel.id == workspace_id,
                WorkspaceModel.owner_user_id == owner_user_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def find_by_slug(self, slug: str) -> Workspace | None:
        result = await self._session.execute(
            select(WorkspaceModel).where(WorkspaceModel.slug == slug)
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def list_owned_by(self, user_id: uuid.UUID) -> list[Workspace]:
        result = await self._session.execute(
            select(WorkspaceModel)
            .where(WorkspaceModel.owner_user_id == user_id)
            .order_by(WorkspaceModel.created_at.asc())
        )
        return [_to_entity(m) for m in result.scalars().all()]

    async def save(self, workspace: Workspace) -> Workspace:
        model = WorkspaceModel(
            id=workspace.id,
            name=workspace.name,
            slug=workspace.slug,
            owner_user_id=workspace.owner_user_id,
            status=workspace.status.value,
            suspended_at=workspace.suspended_at,
            suspended_reason=workspace.suspended_reason,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return _to_entity(model)

    async def delete(self, workspace_id: uuid.UUID) -> None:
        await self._session.execute(
            sql_delete(WorkspaceModel).where(WorkspaceModel.id == workspace_id)
        )
        await self._session.flush()

    async def update(self, workspace: Workspace) -> Workspace:
        await self._session.execute(
            update(WorkspaceModel)
            .where(WorkspaceModel.id == workspace.id)
            .values(
                name=workspace.name,
                slug=workspace.slug,
                status=workspace.status.value,
                suspended_at=workspace.suspended_at,
                suspended_reason=workspace.suspended_reason,
            )
        )
        await self._session.flush()
        result = await self._session.execute(
            select(WorkspaceModel).where(WorkspaceModel.id == workspace.id)
        )
        model = result.scalar_one()
        return _to_entity(model)
