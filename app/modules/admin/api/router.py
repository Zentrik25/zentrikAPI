from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.api.schemas import (
    ActivateWorkspaceRequest,
    AdminActionResponse,
    BanUserRequest,
    DemotePlatformAdminRequest,
    PromotePlatformAdminRequest,
    SuspendWorkspaceRequest,
    SystemFlagResponse,
    SystemMetricsResponse,
    UnbanUserRequest,
    UpdateSystemFlagRequest,
    UsageEntry,
    UserResponse,
    WorkspaceResponse,
    WorkspaceSummary,
)
from app.modules.admin.application.services.admin_app_service import AdminAppService
from app.shared.api.deps import (
    get_current_user_id,
    get_db_session,
    require_platform_admin,
    require_super_admin,
)
from app.shared.api.responses import success_response

router = APIRouter(prefix="/admin", tags=["Admin"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    return ip, ua


# ── Users ────────────────────────────────────────────────────────


@router.get("/users")
async def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    is_banned: bool | None = Query(default=None),
    is_platform_admin: bool | None = Query(default=None),
    user_id: uuid.UUID = Depends(get_current_user_id),
    _admin: bool = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=False)
    r = await svc.list_users(page=page, page_size=page_size, search=search, is_banned=is_banned, is_platform_admin=is_platform_admin)
    return success_response(
        message="Users retrieved",
        data={
            "users": [UserResponse.model_validate(u) for u in r.users],
            "total": r.total, "page": r.page, "page_size": r.page_size,
        },
    )


@router.get("/users/{target_user_id}")
async def get_user_detail(
    target_user_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    _admin: bool = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=False)
    detail = await svc.get_user_detail(target_user_id)
    user = detail["user"]
    return success_response(
        message="User retrieved",
        data={
            "user": {
                **UserResponse.model_validate(user).model_dump(),
                "workspaces": [WorkspaceSummary.model_validate(w) for w in detail["workspaces"]],
                "workspace_count": detail["workspace_count"],
            },
        },
    )


@router.patch("/users/{target_user_id}/ban")
async def ban_user(
    target_user_id: uuid.UUID,
    body: BanUserRequest,
    request: Request,
    user_id: uuid.UUID = Depends(get_current_user_id),
    is_super: bool = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_session),
):
    ip, ua = _client_info(request)
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=is_super, ip_address=ip, user_agent=ua)
    user = await svc.ban_user(user_id=target_user_id, reason=body.reason)
    return success_response(message="User banned", data={"user": UserResponse.model_validate(user)})


@router.patch("/users/{target_user_id}/unban")
async def unban_user(
    target_user_id: uuid.UUID,
    request: Request,
    body: UnbanUserRequest | None = None,
    user_id: uuid.UUID = Depends(get_current_user_id),
    is_super: bool = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_session),
):
    ip, ua = _client_info(request)
    reason = body.reason if body else None
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=is_super, ip_address=ip, user_agent=ua)
    user = await svc.unban_user(user_id=target_user_id, reason=reason)
    return success_response(message="User unbanned", data={"user": UserResponse.model_validate(user)})


@router.patch("/users/{target_user_id}/promote-platform-admin")
async def promote_platform_admin(
    target_user_id: uuid.UUID,
    request: Request,
    body: PromotePlatformAdminRequest | None = None,
    user_id: uuid.UUID = Depends(get_current_user_id),
    is_super: bool = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_session),
):
    ip, ua = _client_info(request)
    set_sa = body.set_super_admin if body else False
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=is_super, ip_address=ip, user_agent=ua)
    user = await svc.promote_platform_admin(user_id=target_user_id, set_super_admin=set_sa)
    return success_response(message="User promoted to platform admin", data={"user": UserResponse.model_validate(user)})


@router.patch("/users/{target_user_id}/demote-platform-admin")
async def demote_platform_admin(
    target_user_id: uuid.UUID,
    request: Request,
    body: DemotePlatformAdminRequest | None = None,
    user_id: uuid.UUID = Depends(get_current_user_id),
    is_super: bool = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_session),
):
    ip, ua = _client_info(request)
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=is_super, ip_address=ip, user_agent=ua)
    user = await svc.demote_platform_admin(user_id=target_user_id)
    return success_response(message="User demoted from platform admin", data={"user": UserResponse.model_validate(user)})


# ── Workspaces ────────────────────────────────────────────────────


@router.get("/workspaces")
async def list_workspaces(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    status_filter: Literal["active", "suspended"] | None = Query(default=None, alias="status"),
    user_id: uuid.UUID = Depends(get_current_user_id),
    _admin: bool = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=False)
    r = await svc.list_workspaces(page=page, page_size=page_size, search=search, status=status_filter)
    return success_response(
        message="Workspaces retrieved",
        data={
            "workspaces": [WorkspaceResponse.model_validate(w) for w in r.workspaces],
            "total": r.total, "page": r.page, "page_size": r.page_size,
        },
    )


@router.get("/workspaces/{workspace_id}")
async def get_workspace_detail(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    _admin: bool = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=False)
    detail = await svc.get_workspace_detail(workspace_id)
    ws = detail["workspace"]
    owner = detail["owner"]
    return success_response(
        message="Workspace retrieved",
        data={
            "workspace": {
                **WorkspaceResponse.model_validate(ws).model_dump(),
                "owner": {"id": str(owner.id), "email": owner.email, "full_name": owner.full_name} if owner else None,
                "channel_count": detail["channel_count"],
                "agent_count": detail["agent_count"],
                "message_count_today": detail["message_count_today"],
            },
        },
    )


@router.patch("/workspaces/{workspace_id}/suspend")
async def suspend_workspace(
    workspace_id: uuid.UUID,
    body: SuspendWorkspaceRequest,
    request: Request,
    user_id: uuid.UUID = Depends(get_current_user_id),
    is_super: bool = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_session),
):
    ip, ua = _client_info(request)
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=is_super, ip_address=ip, user_agent=ua)
    ws = await svc.suspend_workspace(workspace_id=workspace_id, reason=body.reason)
    return success_response(message="Workspace suspended", data={"workspace": WorkspaceResponse.model_validate(ws)})


@router.patch("/workspaces/{workspace_id}/activate")
async def activate_workspace(
    workspace_id: uuid.UUID,
    request: Request,
    body: ActivateWorkspaceRequest | None = None,
    user_id: uuid.UUID = Depends(get_current_user_id),
    is_super: bool = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_session),
):
    ip, ua = _client_info(request)
    reason = body.reason if body else None
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=is_super, ip_address=ip, user_agent=ua)
    ws = await svc.activate_workspace(workspace_id=workspace_id, reason=reason)
    return success_response(message="Workspace activated", data={"workspace": WorkspaceResponse.model_validate(ws)})


# ── System flags ──────────────────────────────────────────────────


@router.get("/system-flags")
async def get_system_flags(
    user_id: uuid.UUID = Depends(get_current_user_id),
    _admin: bool = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=False)
    flags = await svc.get_all_flags()
    return success_response(
        message="System flags retrieved",
        data={"flags": [SystemFlagResponse.model_validate(f) for f in flags]},
    )


@router.patch("/system-flags/{key}")
async def update_system_flag(
    key: str,
    body: UpdateSystemFlagRequest,
    request: Request,
    user_id: uuid.UUID = Depends(get_current_user_id),
    is_super: bool = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_session),
):
    ip, ua = _client_info(request)
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=is_super, ip_address=ip, user_agent=ua)
    flag = await svc.update_system_flag(key=key, value=body.value, reason=body.reason)
    return success_response(message="System flag updated", data={"flag": SystemFlagResponse.model_validate(flag)})


# ── Metrics ───────────────────────────────────────────────────────


@router.get("/metrics")
async def get_system_metrics(
    user_id: uuid.UUID = Depends(get_current_user_id),
    _admin: bool = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=False)
    metrics = await svc.get_system_metrics()
    return success_response(message="System metrics retrieved", data=SystemMetricsResponse.model_validate(metrics).model_dump())


# ── Usage ─────────────────────────────────────────────────────────


@router.get("/usage")
async def get_usage_overview(
    user_id: uuid.UUID = Depends(get_current_user_id),
    _admin: bool = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=False)
    data = await svc.get_usage_overview()
    return success_response(
        message="Usage overview retrieved",
        data={
            "top_by_messages": [UsageEntry.model_validate(e) for e in data["top_by_messages"]],
            "top_by_ai_calls": [UsageEntry.model_validate(e) for e in data["top_by_ai_calls"]],
        },
    )


# ── Audit log ─────────────────────────────────────────────────────


@router.get("/audit-log")
async def get_audit_log(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    action: Literal["ban_user", "unban_user", "suspend_workspace", "activate_workspace", "promote_platform_admin", "demote_platform_admin", "update_system_flag"] | None = Query(default=None),
    target_type: Literal["user", "workspace", "system_flag"] | None = Query(default=None),
    admin_user_id: uuid.UUID | None = Query(default=None),
    user_id: uuid.UUID = Depends(get_current_user_id),
    _admin: bool = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AdminAppService(db, admin_user_id=user_id, is_super_admin=False)
    actions, total = await svc.list_actions(
        page=page, page_size=page_size, action=action,
        target_type=target_type, admin_user_id=admin_user_id,
    )
    return success_response(
        message="Audit log retrieved",
        data={
            "actions": [AdminActionResponse.model_validate(a) for a in actions],
            "total": total, "page": page, "page_size": page_size,
        },
    )
