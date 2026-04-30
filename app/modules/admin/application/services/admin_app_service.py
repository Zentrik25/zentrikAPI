from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.application.commands.activate_workspace import (
    ActivateWorkspaceCommand, ActivateWorkspaceHandler,
)
from app.modules.admin.application.commands.ban_user import BanUserCommand, BanUserHandler
from app.modules.admin.application.commands.demote_platform_admin import (
    DemotePlatformAdminCommand, DemotePlatformAdminHandler,
)
from app.modules.admin.application.commands.promote_platform_admin import (
    PromotePlatformAdminCommand, PromotePlatformAdminHandler,
)
from app.modules.admin.application.commands.suspend_workspace import (
    SuspendWorkspaceCommand, SuspendWorkspaceHandler,
)
from app.modules.admin.application.commands.unban_user import UnbanUserCommand, UnbanUserHandler
from app.modules.admin.application.commands.update_system_flag import (
    UpdateSystemFlagCommand, UpdateSystemFlagHandler,
)
from app.modules.admin.application.queries.get_system_metrics import GetSystemMetricsQuery
from app.modules.admin.application.queries.get_user_detail import GetUserDetailQuery
from app.modules.admin.application.queries.get_usage_overview import GetUsageOverviewQuery
from app.modules.admin.application.queries.get_workspace_detail import GetWorkspaceDetailQuery
from app.modules.admin.application.queries.list_users import ListUsersQuery
from app.modules.admin.application.queries.list_workspaces import ListWorkspacesQuery
from app.modules.admin.infrastructure.models import SystemFlagModel
from app.modules.admin.infrastructure.repository import (
    AdminRepository, SystemMetrics, UsageEntry, UserProjection,
    WorkspaceProjection,
)


class AdminAppService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        admin_user_id: uuid.UUID,
        is_super_admin: bool,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        r = AdminRepository(session)
        self._repo = r
        self._admin_id = admin_user_id
        self._is_super = is_super_admin
        self._ip = ip_address
        self._ua = user_agent

        self._ban = BanUserHandler(r)
        self._unban = UnbanUserHandler(r)
        self._promote = PromotePlatformAdminHandler(r)
        self._demote = DemotePlatformAdminHandler(r)
        self._suspend_ws = SuspendWorkspaceHandler(r)
        self._activate_ws = ActivateWorkspaceHandler(r)
        self._update_flag = UpdateSystemFlagHandler(r)

        self._list_users = ListUsersQuery(r)
        self._get_user = GetUserDetailQuery(r)
        self._list_workspaces = ListWorkspacesQuery(r)
        self._get_workspace = GetWorkspaceDetailQuery(r)
        self._metrics = GetSystemMetricsQuery(r)
        self._usage = GetUsageOverviewQuery(r)

    # ── User management ────────────────────────────────────────

    async def ban_user(self, *, user_id: uuid.UUID, reason: str) -> UserProjection:
        return await self._ban.handle(BanUserCommand(
            user_id=user_id, reason=reason, admin_user_id=self._admin_id,
            admin_is_super_admin=self._is_super, ip_address=self._ip, user_agent=self._ua,
        ))

    async def unban_user(self, *, user_id: uuid.UUID, reason: str | None = None) -> UserProjection:
        return await self._unban.handle(UnbanUserCommand(
            user_id=user_id, admin_user_id=self._admin_id, reason=reason,
            ip_address=self._ip, user_agent=self._ua,
        ))

    async def promote_platform_admin(
        self, *, user_id: uuid.UUID, set_super_admin: bool = False,
    ) -> UserProjection:
        return await self._promote.handle(PromotePlatformAdminCommand(
            user_id=user_id, set_super_admin=set_super_admin,
            admin_user_id=self._admin_id, admin_is_super_admin=self._is_super,
            ip_address=self._ip, user_agent=self._ua,
        ))

    async def demote_platform_admin(self, *, user_id: uuid.UUID) -> UserProjection:
        return await self._demote.handle(DemotePlatformAdminCommand(
            user_id=user_id, admin_user_id=self._admin_id,
            admin_is_super_admin=self._is_super, ip_address=self._ip, user_agent=self._ua,
        ))

    # ── Workspace management ───────────────────────────────────

    async def suspend_workspace(
        self, *, workspace_id: uuid.UUID, reason: str,
    ) -> WorkspaceProjection:
        return await self._suspend_ws.handle(SuspendWorkspaceCommand(
            workspace_id=workspace_id, reason=reason, admin_user_id=self._admin_id,
            ip_address=self._ip, user_agent=self._ua,
        ))

    async def activate_workspace(
        self, *, workspace_id: uuid.UUID, reason: str | None = None,
    ) -> WorkspaceProjection:
        return await self._activate_ws.handle(ActivateWorkspaceCommand(
            workspace_id=workspace_id, admin_user_id=self._admin_id, reason=reason,
            ip_address=self._ip, user_agent=self._ua,
        ))

    # ── System flags ───────────────────────────────────────────

    async def update_system_flag(
        self, *, key: str, value: dict[str, Any], reason: str,
    ) -> SystemFlagModel:
        return await self._update_flag.handle(UpdateSystemFlagCommand(
            key=key, value=value, reason=reason, admin_user_id=self._admin_id,
            admin_is_super_admin=self._is_super, ip_address=self._ip, user_agent=self._ua,
        ))

    # ── Queries ────────────────────────────────────────────────

    async def list_users(self, **kwargs: Any) -> Any:
        return await self._list_users.execute(**kwargs)

    async def get_user_detail(self, user_id: uuid.UUID) -> dict[str, Any]:
        user = await self._get_user.execute(user_id)
        workspaces = await self._repo.get_user_workspaces(user_id)
        return {"user": user, "workspaces": workspaces, "workspace_count": len(workspaces)}

    async def list_workspaces(self, **kwargs: Any) -> Any:
        return await self._list_workspaces.execute(**kwargs)

    async def get_workspace_detail(self, workspace_id: uuid.UUID) -> dict[str, Any]:
        ws = await self._get_workspace.execute(workspace_id)
        owner = await self._repo.get_workspace_owner(workspace_id)
        channel_count = await self._repo.get_workspace_channel_count(workspace_id)
        agent_count = await self._repo.get_workspace_agent_count(workspace_id)
        msg_today = await self._repo.get_workspace_message_count_today(workspace_id)
        return {
            "workspace": ws, "owner": owner,
            "channel_count": channel_count, "agent_count": agent_count,
            "message_count_today": msg_today,
        }

    async def get_system_metrics(self) -> SystemMetrics:
        return await self._metrics.execute()

    async def get_usage_overview(self) -> dict[str, list[UsageEntry]]:
        by_messages, by_ai = await self._usage.execute()
        return {"top_by_messages": by_messages, "top_by_ai_calls": by_ai}

    async def get_all_flags(self) -> list[SystemFlagModel]:
        return await self._repo.get_all_flags()

    async def list_actions(self, **kwargs: Any) -> Any:
        return await self._repo.list_actions(**kwargs)
