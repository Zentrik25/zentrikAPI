from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.infrastructure.models import AdminActionModel, SystemFlagModel
from app.modules.iam.infrastructure.models import RefreshTokenModel, UserModel
from app.modules.tenants.infrastructure.models import WorkspaceModel

_ALLOWED_TABLES = {
    "whatsapp_messages",
    "ai_reply_logs",
    "whatsapp_configs",
    "agents",
}

_ALLOWED_COLUMNS = {
    "tenant_id",
    "created_at",
}


def _safe_identifier(value: str, allowed: set[str], label: str = "identifier") -> str:
    if value not in allowed:
        raise ValueError(f"Invalid {label}: {value}")
    return value


# ── Projections ────────────────────────────────────────────────────


@dataclass
class UserProjection:
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    is_platform_admin: bool
    is_super_admin: bool
    is_banned: bool
    banned_at: datetime | None
    banned_reason: str | None
    email_verified: bool
    created_at: datetime
    updated_at: datetime


@dataclass
class WorkspaceProjection:
    id: uuid.UUID
    name: str
    slug: str
    owner_user_id: uuid.UUID
    status: str
    suspended_at: datetime | None
    suspended_reason: str | None
    created_at: datetime
    updated_at: datetime


@dataclass
class OwnerProjection:
    id: uuid.UUID
    email: str
    full_name: str


@dataclass
class UserWorkspaceSummary:
    id: uuid.UUID
    name: str
    slug: str
    status: str
    owner_user_id: uuid.UUID


@dataclass
class SystemMetrics:
    total_users: int
    total_active_users: int
    total_banned_users: int
    total_workspaces: int
    total_suspended_workspaces: int
    messages_today: int = 0
    ai_calls_today: int = 0
    webhooks_today: int = 0


@dataclass
class UsageEntry:
    workspace_id: uuid.UUID
    workspace_name: str
    message_count: int
    ai_call_count: int


# ── Repository ─────────────────────────────────────────────────────


class AdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── User queries ─────────────────────────────────────────────

    async def list_users(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        is_banned: bool | None = None,
        is_platform_admin: bool | None = None,
    ) -> tuple[list[UserProjection], int]:
        q = select(UserModel)
        cnt = select(func.count(UserModel.id))

        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            filt = UserModel.email.ilike(like, escape="\\") | UserModel.full_name.ilike(like, escape="\\")
            q = q.where(filt)
            cnt = cnt.where(filt)
        if is_banned is not None:
            q = q.where(UserModel.is_banned == is_banned)
            cnt = cnt.where(UserModel.is_banned == is_banned)
        if is_platform_admin is not None:
            q = q.where(UserModel.is_platform_admin == is_platform_admin)
            cnt = cnt.where(UserModel.is_platform_admin == is_platform_admin)

        total = (await self._session.execute(cnt)).scalar() or 0
        q = q.order_by(UserModel.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        rows = (await self._session.execute(q)).scalars().all()
        return [_user_proj(m) for m in rows], total

    async def get_user(self, user_id: uuid.UUID) -> UserProjection | None:
        m = await self._session.get(UserModel, user_id)
        return _user_proj(m) if m else None

    async def get_user_workspaces(self, user_id: uuid.UUID) -> list[UserWorkspaceSummary]:
        result = await self._session.execute(
            select(WorkspaceModel)
            .where(WorkspaceModel.owner_user_id == user_id)
            .order_by(WorkspaceModel.created_at.desc())
        )
        rows = result.scalars().all()
        return [
            UserWorkspaceSummary(
                id=r.id, name=r.name, slug=r.slug,
                status=r.status, owner_user_id=r.owner_user_id,
            )
            for r in rows
        ]

    async def update_user(self, user_id: uuid.UUID, **values: object) -> UserProjection | None:
        values["updated_at"] = datetime.now(UTC)
        await self._session.execute(
            update(UserModel).where(UserModel.id == user_id).values(**values)
        )
        await self._session.flush()
        return await self.get_user(user_id)

    # ── Token revocation ─────────────────────────────────────────

    async def revoke_user_tokens(self, user_id: uuid.UUID) -> int:
        result = await self._session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id == user_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )
        await self._session.flush()
        return result.rowcount

    # ── Workspace queries ────────────────────────────────────────

    async def list_workspaces(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        status: str | None = None,
    ) -> tuple[list[WorkspaceProjection], int]:
        q = select(WorkspaceModel)
        cnt = select(func.count(WorkspaceModel.id))

        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            filt = WorkspaceModel.name.ilike(like, escape="\\") | WorkspaceModel.slug.ilike(like, escape="\\")
            q = q.where(filt)
            cnt = cnt.where(filt)
        if status:
            q = q.where(WorkspaceModel.status == status)
            cnt = cnt.where(WorkspaceModel.status == status)

        total = (await self._session.execute(cnt)).scalar() or 0
        q = q.order_by(WorkspaceModel.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        rows = (await self._session.execute(q)).scalars().all()
        return [_ws_proj(m) for m in rows], total

    async def get_workspace(self, workspace_id: uuid.UUID) -> WorkspaceProjection | None:
        m = await self._session.get(WorkspaceModel, workspace_id)
        return _ws_proj(m) if m else None

    async def get_workspace_owner(self, workspace_id: uuid.UUID) -> OwnerProjection | None:
        ws = await self.get_workspace(workspace_id)
        if ws is None:
            return None
        user = await self.get_user(ws.owner_user_id)
        if user is None:
            return None
        return OwnerProjection(id=user.id, email=user.email, full_name=user.full_name)

    async def get_workspace_channel_count(self, workspace_id: uuid.UUID) -> int:
        return await self._count_where("whatsapp_configs", "tenant_id", workspace_id)

    async def get_workspace_agent_count(self, workspace_id: uuid.UUID) -> int:
        return await self._count_where("agents", "tenant_id", workspace_id)

    async def get_workspace_message_count_today(self, workspace_id: uuid.UUID) -> int:
        try:
            result = await self._session.execute(
                text(
                    "SELECT COUNT(*) FROM whatsapp_messages "
                    "WHERE tenant_id = :tid AND created_at >= :since"
                ),
                {"tid": workspace_id, "since": _midnight_utc()},
            )
            return result.scalar() or 0
        except Exception:
            return 0

    async def update_workspace(self, workspace_id: uuid.UUID, **values: object) -> WorkspaceProjection | None:
        values["updated_at"] = datetime.now(UTC)
        await self._session.execute(
            update(WorkspaceModel).where(WorkspaceModel.id == workspace_id).values(**values)
        )
        await self._session.flush()
        return await self.get_workspace(workspace_id)

    # ── Admin audit log ──────────────────────────────────────────

    async def log_action(
        self,
        *,
        admin_user_id: uuid.UUID,
        action: str,
        target_type: str,
        target_id: uuid.UUID | None = None,
        reason: str | None = None,
        action_metadata: dict | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        self._session.add(AdminActionModel(
            admin_user_id=admin_user_id, action=action, target_type=target_type,
            target_id=target_id, reason=reason, action_metadata=action_metadata,
            ip_address=ip_address, user_agent=user_agent,
        ))
        await self._session.flush()

    async def list_actions(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        admin_user_id: uuid.UUID | None = None,
        action: str | None = None,
        target_type: str | None = None,
    ) -> tuple[list[AdminActionModel], int]:
        q = select(AdminActionModel)
        cnt = select(func.count(AdminActionModel.id))

        if admin_user_id:
            q = q.where(AdminActionModel.admin_user_id == admin_user_id)
            cnt = cnt.where(AdminActionModel.admin_user_id == admin_user_id)
        if action:
            q = q.where(AdminActionModel.action == action)
            cnt = cnt.where(AdminActionModel.action == action)
        if target_type:
            q = q.where(AdminActionModel.target_type == target_type)
            cnt = cnt.where(AdminActionModel.target_type == target_type)

        total = (await self._session.execute(cnt)).scalar() or 0
        q = q.order_by(AdminActionModel.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        rows = (await self._session.execute(q)).scalars().all()
        return rows, total

    # ── System flags ─────────────────────────────────────────────

    async def get_flag(self, key: str) -> SystemFlagModel | None:
        result = await self._session.execute(
            select(SystemFlagModel).where(SystemFlagModel.key == key)
        )
        return result.scalar_one_or_none()

    async def get_all_flags(self) -> list[SystemFlagModel]:
        result = await self._session.execute(select(SystemFlagModel).order_by(SystemFlagModel.key))
        return list(result.scalars().all())

    async def upsert_flag(
        self, *, key: str, value: dict, description: str | None = None,
        updated_by: uuid.UUID | None = None,
    ) -> SystemFlagModel:
        existing = await self.get_flag(key)
        if existing:
            existing.value = value
            if description is not None:
                existing.description = description
            existing.updated_by = updated_by
            await self._session.flush()
            return existing
        model = SystemFlagModel(key=key, value=value, description=description, updated_by=updated_by)
        self._session.add(model)
        await self._session.flush()
        return model

    # ── Metrics ──────────────────────────────────────────────────

    async def get_system_metrics(self) -> SystemMetrics:
        total_users = (await self._session.execute(select(func.count(UserModel.id)))).scalar() or 0
        active_users = (await self._session.execute(
            select(func.count(UserModel.id)).where(UserModel.is_active == True, UserModel.is_banned == False)
        )).scalar() or 0
        banned_users = (await self._session.execute(
            select(func.count(UserModel.id)).where(UserModel.is_banned == True)
        )).scalar() or 0
        total_ws = (await self._session.execute(select(func.count(WorkspaceModel.id)))).scalar() or 0
        suspended_ws = (await self._session.execute(
            select(func.count(WorkspaceModel.id)).where(WorkspaceModel.status == "suspended")
        )).scalar() or 0

        messages_today = await self._count_since("whatsapp_messages", _midnight_utc())
        webhooks_today = 0  # no dedicated webhook events table yet
        ai_calls_today = await self._count_since("ai_reply_logs", _midnight_utc()) if await self._table_exists("ai_reply_logs") else 0

        return SystemMetrics(
            total_users=total_users, total_active_users=active_users,
            total_banned_users=banned_users, total_workspaces=total_ws,
            total_suspended_workspaces=suspended_ws,
            messages_today=messages_today, ai_calls_today=ai_calls_today,
            webhooks_today=webhooks_today,
        )

    # ── Usage ────────────────────────────────────────────────────

    async def get_usage_overview(self) -> tuple[list[UsageEntry], list[UsageEntry]]:
        by_messages = await self._usage_ranking("whatsapp_messages", "tenant_id")
        by_ai = await self._usage_ranking("ai_reply_logs", "tenant_id") if await self._table_exists("ai_reply_logs") else []
        return by_messages, by_ai

    async def _usage_ranking(self, table: str, tenant_col: str) -> list[UsageEntry]:
        table = _safe_identifier(table, _ALLOWED_TABLES, "table")
        tenant_col = _safe_identifier(tenant_col, _ALLOWED_COLUMNS, "column")
        try:
            result = await self._session.execute(
                text(
                    f'SELECT t.id, t.name, COUNT(*) AS cnt FROM "{table}" m '
                    f"JOIN tenants t ON t.id = m.{tenant_col} "
                    f"GROUP BY t.id, t.name ORDER BY cnt DESC LIMIT 10"
                )
            )
            return [
                UsageEntry(workspace_id=row[0], workspace_name=row[1], message_count=row[2], ai_call_count=0)
                for row in result
            ]
        except Exception:
            return []

    # ── Helpers ──────────────────────────────────────────────────

    async def _count_where(self, table: str, col: str, value: object) -> int:
        table = _safe_identifier(table, _ALLOWED_TABLES, "table")
        col = _safe_identifier(col, _ALLOWED_COLUMNS, "column")
        try:
            result = await self._session.execute(
                text(f"SELECT COUNT(*) FROM {table} WHERE {col} = :val"), {"val": value}
            )
            return result.scalar() or 0
        except Exception:
            return 0

    async def _count_since(self, table: str, since: datetime) -> int:
        table = _safe_identifier(table, _ALLOWED_TABLES, "table")
        try:
            result = await self._session.execute(
                text(f"SELECT COUNT(*) FROM {table} WHERE created_at >= :since"), {"since": since}
            )
            return result.scalar() or 0
        except Exception:
            return 0

    async def _table_exists(self, table: str) -> bool:
        table = _safe_identifier(table, _ALLOWED_TABLES, "table")
        try:
            await self._session.execute(text(f"SELECT 1 FROM {table} LIMIT 0"))
            return True
        except Exception:
            return False


# ── Mappers ───────────────────────────────────────────────────────


def _user_proj(m: UserModel) -> UserProjection:
    return UserProjection(
        id=m.id, email=m.email, full_name=m.full_name,
        is_active=m.is_active, is_platform_admin=m.is_platform_admin,
        is_super_admin=m.is_super_admin, is_banned=m.is_banned,
        banned_at=m.banned_at, banned_reason=m.banned_reason,
        email_verified=m.email_verified, created_at=m.created_at, updated_at=m.updated_at,
    )


def _ws_proj(m: WorkspaceModel) -> WorkspaceProjection:
    return WorkspaceProjection(
        id=m.id, name=m.name, slug=m.slug, owner_user_id=m.owner_user_id,
        status=m.status, suspended_at=m.suspended_at, suspended_reason=m.suspended_reason,
        created_at=m.created_at, updated_at=m.updated_at,
    )


def _midnight_utc() -> datetime:
    return datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
