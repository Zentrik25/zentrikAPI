"""Kill-switch helpers for system-wide feature toggles.

These functions are deliberately lightweight — they import nothing from the rest
of the admin module to keep the dependency direction clean (callers depend on
admin, admin does not depend on callers).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.infrastructure.models import SystemFlagModel


async def is_flag_enabled(db: AsyncSession, key: str) -> bool:
    result = await db.execute(
        select(SystemFlagModel.value).where(SystemFlagModel.key == key)
    )
    row = result.one_or_none()
    if row is None:
        return True  # missing flag = enabled (safe default)
    return bool(row[0].get("enabled", True))


async def is_registration_enabled(db: AsyncSession) -> bool:
    return await is_flag_enabled(db, "registration_enabled")


async def is_webhook_processing_enabled(db: AsyncSession) -> bool:
    return await is_flag_enabled(db, "webhook_processing_enabled")


async def is_ai_enabled(db: AsyncSession) -> bool:
    return await is_flag_enabled(db, "ai_enabled")


async def is_maintenance_mode(db: AsyncSession) -> bool:
    return await is_flag_enabled(db, "maintenance_mode")


async def is_workspace_suspended(db: AsyncSession, tenant_id: str) -> bool:
    from sqlalchemy import text

    result = await db.execute(
        text("SELECT status FROM tenants WHERE id = :id"), {"id": tenant_id}
    )
    row = result.one_or_none()
    return row is not None and row[0] == "suspended"
