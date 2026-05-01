"""Comprehensive admin API endpoint test — exercises all 15 routes.

Usage:  python scripts/test_admin_endpoints.py
Output: docs/admin-api-test-results.md
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-for-admin-docs")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

import asyncio
from sqlalchemy import insert, text
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool

from app.bootstrap.app_factory import create_app
from app.shared.db.base import Base
from app.shared.api.deps import get_db_session
from app.shared.kernel.security import create_access_token, hash_password
from app.modules.iam.infrastructure.models import UserModel
from app.modules.tenants.infrastructure.models import WorkspaceModel

# ── Setup ──────────────────────────────────────────────────────────

OUTPUT = Path(__file__).resolve().parent.parent / "docs" / "admin-api-test-results.md"
LINES: list[str] = []


def log(s: str = "") -> None:
    print(s)
    LINES.append(s)


async def setup():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    # ── Seed users ──────────────────────────────────────────────
    admin_id = uuid.uuid4()
    user_id = uuid.uuid4()
    banned_id = uuid.uuid4()
    platform_id = uuid.uuid4()
    ws_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    async with factory() as s:
        # Super admin
        await s.execute(insert(UserModel).values(
            id=admin_id, email="superadmin@zentrik.ai",
            password_hash=hash_password("SuperAdmin1!"), full_name="Super Admin",
            email_verified=True, is_active=True,
            is_platform_admin=True, is_super_admin=True,
            created_at=now, updated_at=now,
        ))
        # Regular user
        await s.execute(insert(UserModel).values(
            id=user_id, email="user@example.com",
            password_hash=hash_password("UserPass1!"), full_name="John Doe",
            email_verified=True, is_active=True,
            created_at=now, updated_at=now,
        ))
        # Banned user
        await s.execute(insert(UserModel).values(
            id=banned_id, email="banned@example.com",
            password_hash=hash_password("Banned1!"), full_name="Banned User",
            email_verified=True, is_active=True, is_banned=True,
            banned_at=now, banned_reason="Previous abuse",
            created_at=now, updated_at=now,
        ))
        # Platform admin only (not super)
        await s.execute(insert(UserModel).values(
            id=platform_id, email="platform@zentrik.ai",
            password_hash=hash_password("Platform1!"), full_name="Platform Admin",
            email_verified=True, is_active=True, is_platform_admin=True,
            is_super_admin=False,
            created_at=now, updated_at=now,
        ))
        # Workspace
        await s.execute(insert(WorkspaceModel).values(
            id=ws_id, name="Acme Corp", slug="acme-corp",
            owner_user_id=user_id, status="active",
            created_at=now, updated_at=now,
        ))
        await s.commit()

    # ── App with overrides ──────────────────────────────────────
    app = create_app()

    async def ovr() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db_session] = ovr

    from starlette.testclient import TestClient
    client = TestClient(app)

    admin_token = create_access_token(str(admin_id), expires_delta=timedelta(hours=1))
    platform_token = create_access_token(str(platform_id), expires_delta=timedelta(hours=1))
    user_token = create_access_token(str(user_id), expires_delta=timedelta(hours=1))

    AUTH = {"Authorization": f"Bearer {admin_token}"}
    PLATFORM = {"Authorization": f"Bearer {platform_token}"}
    USER_AUTH = {"Authorization": f"Bearer {user_token}"}

    # ── Test all endpoints ──────────────────────────────────────

    log("# Admin API — Endpoint Test Results\n")
    log(f"**Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    log(f"\n**Test IDs:** admin={admin_id}, user={user_id}, banned={banned_id}, platform={platform_id}, workspace={ws_id}\n")
    log("---\n")

    def call(method: str, path: str, headers: dict | None = None, body: dict | None = None, expect: int = 200):
        r = client.request(method, f"/api/v1{path}", json=body, headers=headers or {})
        status_ok = r.status_code == expect
        icon = "✓" if status_ok else "✗"
        log(f"### {icon} {method} {path}  →  `{r.status_code}` (expected `{expect}`)\n")
        try:
            resp = r.json()
            log("```json")
            log(json.dumps(resp, indent=2, default=str))
            log("```\n")
        except Exception:
            log(f"```\n{r.text[:2000]}\n```\n")
        return r

    # ── 1. GET /admin/users ─────────────────────────────────────
    log("## 1. GET /admin/users — List Users\n")
    call("GET", "/admin/users", headers=AUTH)
    call("GET", "/admin/users?search=admin", headers=AUTH)
    call("GET", "/admin/users?is_banned=true", headers=AUTH)
    call("GET", "/admin/users?is_platform_admin=true", headers=AUTH)
    log("**Auth checks:**")
    call("GET", "/admin/users", headers=USER_AUTH, expect=403)  # regular user denied
    call("GET", "/admin/users", headers=None, expect=401)         # unauthenticated

    # ── 2. GET /admin/users/{id} ────────────────────────────────
    log("## 2. GET /admin/users/{id} — User Detail\n")
    call("GET", f"/admin/users/{user_id}", headers=AUTH)
    call("GET", f"/admin/users/{uuid.uuid4()}", headers=AUTH, expect=404)
    log("**Auth check:**")
    call("GET", f"/admin/users/{user_id}", headers=USER_AUTH, expect=403)

    # ── 3. PATCH /admin/users/{id}/ban ──────────────────────────
    log("## 3. PATCH /admin/users/{id}/ban — Ban User\n")
    call("PATCH", f"/admin/users/{user_id}/ban", headers=AUTH, body={"reason": "Violating terms of service"})
    log("**Edge cases:**")
    call("PATCH", f"/admin/users/{user_id}/ban", headers=AUTH, body={"reason": "double ban"}, expect=422)  # already banned
    call("PATCH", f"/admin/users/{admin_id}/ban", headers=AUTH, body={"reason": "self"}, expect=422)  # self-ban
    call("PATCH", f"/admin/users/{user_id}/ban", headers=AUTH, body={}, expect=422)  # missing reason
    log("**Auth check:**")
    call("PATCH", f"/admin/users/{user_id}/ban", headers=PLATFORM, body={"reason": "test"}, expect=403)  # platform-only can't ban

    # ── 4. PATCH /admin/users/{id}/unban ────────────────────────
    log("## 4. PATCH /admin/users/{id}/unban — Unban User\n")
    call("PATCH", f"/admin/users/{user_id}/unban", headers=AUTH)
    call("PATCH", f"/admin/users/{platform_id}/unban", headers=AUTH, expect=422)  # not banned
    log("**Auth check:**")
    call("PATCH", f"/admin/users/{user_id}/unban", headers=USER_AUTH, expect=403)

    # ── 5. PATCH .../promote-platform-admin ─────────────────────
    log("## 5. PATCH /admin/users/{id}/promote-platform-admin — Promote\n")
    call("PATCH", f"/admin/users/{user_id}/promote-platform-admin", headers=AUTH)
    call("PATCH", f"/admin/users/{user_id}/promote-platform-admin", headers=AUTH, expect=422)  # already admin
    log("**Auth check:**")
    call("PATCH", f"/admin/users/{user_id}/promote-platform-admin", headers=PLATFORM, expect=403)  # platform-only can't promote

    # ── 6. PATCH .../demote-platform-admin ──────────────────────
    log("## 6. PATCH /admin/users/{id}/demote-platform-admin — Demote\n")
    call("PATCH", f"/admin/users/{user_id}/demote-platform-admin", headers=AUTH)
    call("PATCH", f"/admin/users/{user_id}/demote-platform-admin", headers=AUTH, expect=422)  # not admin anymore
    log("**Auth check:**")
    call("PATCH", f"/admin/users/{platform_id}/demote-platform-admin", headers=PLATFORM, expect=403)

    # ── 7. GET /admin/workspaces ────────────────────────────────
    log("## 7. GET /admin/workspaces — List Workspaces\n")
    call("GET", "/admin/workspaces", headers=AUTH)
    call("GET", "/admin/workspaces?status=active", headers=AUTH)
    call("GET", "/admin/workspaces?search=acme", headers=AUTH)
    log("**Auth check:**")
    call("GET", "/admin/workspaces", headers=USER_AUTH, expect=403)

    # ── 8. GET /admin/workspaces/{id} ───────────────────────────
    log("## 8. GET /admin/workspaces/{id} — Workspace Detail\n")
    call("GET", f"/admin/workspaces/{ws_id}", headers=AUTH)
    call("GET", f"/admin/workspaces/{uuid.uuid4()}", headers=AUTH, expect=404)

    # ── 9. PATCH /admin/workspaces/{id}/suspend ─────────────────
    log("## 9. PATCH /admin/workspaces/{id}/suspend — Suspend Workspace\n")
    call("PATCH", f"/admin/workspaces/{ws_id}/suspend", headers=AUTH, body={"reason": "Terms violation — spam activity"})
    call("PATCH", f"/admin/workspaces/{ws_id}/suspend", headers=AUTH, body={"reason": "double"}, expect=422)
    log("**Auth check:**")
    call("PATCH", f"/admin/workspaces/{ws_id}/suspend", headers=PLATFORM, body={"reason": "t"}, expect=403)

    # ── 10. PATCH /admin/workspaces/{id}/activate ───────────────
    log("## 10. PATCH /admin/workspaces/{id}/activate — Activate Workspace\n")
    call("PATCH", f"/admin/workspaces/{ws_id}/activate", headers=AUTH)
    call("PATCH", f"/admin/workspaces/{ws_id}/activate", headers=AUTH, expect=422)  # already active
    log("**Auth check:**")
    call("PATCH", f"/admin/workspaces/{ws_id}/activate", headers=PLATFORM, expect=403)

    # ── 11. GET /admin/system-flags ─────────────────────────────
    log("## 11. GET /admin/system-flags — List System Flags\n")
    call("GET", "/admin/system-flags", headers=AUTH)

    # ── 12. PATCH /admin/system-flags/{key} ─────────────────────
    log("## 12. PATCH /admin/system-flags/{key} — Update System Flag\n")
    call("PATCH", "/admin/system-flags/ai_enabled", headers=AUTH, body={"value": {"enabled": False}, "reason": "Emergency maintenance"})
    call("PATCH", "/admin/system-flags/ai_enabled", headers=AUTH, body={"value": {"enabled": True}, "reason": "Restoring service"})
    call("PATCH", "/admin/system-flags/registration_enabled", headers=AUTH, body={"value": {"enabled": False}, "reason": "Blocking signups"})
    call("PATCH", "/admin/system-flags/registration_enabled", headers=PLATFORM, body={"value": {"enabled": True}, "reason": "t"}, expect=403)
    call("PATCH", "/admin/system-flags/ai_enabled", headers=AUTH, body={"value": {}}, expect=422)  # missing reason

    # ── 13. GET /admin/metrics ──────────────────────────────────
    log("## 13. GET /admin/metrics — System Metrics\n")
    call("GET", "/admin/metrics", headers=AUTH)
    call("GET", "/admin/metrics", headers=USER_AUTH, expect=403)

    # ── 14. GET /admin/usage ────────────────────────────────────
    log("## 14. GET /admin/usage — Usage Overview\n")
    call("GET", "/admin/usage", headers=AUTH)

    # ── 15. GET /admin/audit-log ────────────────────────────────
    log("## 15. GET /admin/audit-log — Audit Log\n")
    call("GET", "/admin/audit-log", headers=AUTH)
    call("GET", "/admin/audit-log?action=ban_user", headers=AUTH)
    call("GET", "/admin/audit-log?target_type=user", headers=AUTH)
    call("GET", "/admin/audit-log?action=ban_user&page=1&page_size=5", headers=AUTH)
    log("**Auth check:**")
    call("GET", "/admin/audit-log", headers=USER_AUTH, expect=403)

    # ── Kill switch verification ────────────────────────────────
    log("---\n## Kill Switch Verification\n")

    log("### Registration kill switch (`registration_enabled=false`)\n")
    # Re-ban user for token revocation test
    call("PATCH", f"/admin/users/{user_id}/ban", headers=AUTH, body={"reason": "test"})
    call("PATCH", "/admin/system-flags/registration_enabled", headers=AUTH, body={"value": {"enabled": False}, "reason": "Kill switch test"})
    call("POST", "/auth/register", headers=None, body={"email": "new@test.com", "password": "NewPass1!", "full_name": "New User"}, expect=403)
    call("PATCH", "/admin/system-flags/registration_enabled", headers=AUTH, body={"value": {"enabled": True}, "reason": "Re-enable"})

    log("### Webhook processing kill switch (`webhook_processing_enabled=false`)\n")
    call("PATCH", "/admin/system-flags/webhook_processing_enabled", headers=AUTH, body={"value": {"enabled": False}, "reason": "Kill switch test"})
    call("POST", "/channels/whatsapp/webhook", headers={"x-hub-signature-256": "sha256=any"}, body={"entry": []})
    call("PATCH", "/admin/system-flags/webhook_processing_enabled", headers=AUTH, body={"value": {"enabled": True}, "reason": "Re-enable"})

    # ── Write output ────────────────────────────────────────────
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(LINES), encoding="utf-8")
    log(f"\n---\n**Docs saved to:** `{OUTPUT}`")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(setup())
