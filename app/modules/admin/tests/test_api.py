from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.bootstrap.app_factory import create_app
from app.shared.api.deps import get_db_session


@pytest.fixture
def client(session_factory, seed_admin) -> TestClient:
    from collections.abc import AsyncGenerator

    app = create_app()

    async def _override_db() -> AsyncGenerator:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db_session] = _override_db
    tc = TestClient(app)
    try:
        yield tc
    finally:
        app.dependency_overrides.clear()


def _patch(url: str, json: dict, headers: dict, c: TestClient):
    return c.patch(url, json=json, headers=headers)


# ── Auth ──────────────────────────────────────────────────────────

@pytest.mark.integration
class TestAdminAuth:
    def test_unauthenticated(self, client) -> None:
        assert client.get("/api/v1/admin/users").status_code == 401

    def test_regular_user(self, client, user_auth_headers) -> None:
        assert client.get("/api/v1/admin/users", headers=user_auth_headers).status_code == 403

    def test_platform_admin(self, client, platform_auth_headers) -> None:
        r = client.get("/api/v1/admin/users", headers=platform_auth_headers)
        assert r.status_code == 200 and r.json()["success"] is True

    def test_super_admin(self, client, admin_auth_headers) -> None:
        r = client.get("/api/v1/admin/users", headers=admin_auth_headers)
        assert r.status_code == 200 and r.json()["success"] is True


# ── Users ──────────────────────────────────────────────────────────

@pytest.mark.integration
class TestListUsers:
    def test_paginated(self, client, admin_auth_headers) -> None:
        r = client.get("/api/v1/admin/users", headers=admin_auth_headers)
        d = r.json()["data"]
        assert r.status_code == 200 and "users" in d and "total" in d and "page" in d

    def test_search(self, client, admin_auth_headers) -> None:
        r = client.get("/api/v1/admin/users?search=admin", headers=admin_auth_headers)
        assert r.status_code == 200 and r.json()["data"]["total"] >= 1

    def test_banned_filter(self, client, admin_auth_headers) -> None:
        assert client.get("/api/v1/admin/users?is_banned=false", headers=admin_auth_headers).status_code == 200

    def test_platform_admin_filter(self, client, admin_auth_headers) -> None:
        assert client.get("/api/v1/admin/users?is_platform_admin=true", headers=admin_auth_headers).status_code == 200


@pytest.mark.integration
class TestGetUserDetail:
    def test_returns_with_workspaces(self, client, admin_auth_headers, seed_regular_user) -> None:
        r = client.get(f"/api/v1/admin/users/{seed_regular_user}", headers=admin_auth_headers)
        u = r.json()["data"]["user"]
        assert r.status_code == 200 and u["id"] == str(seed_regular_user) and "workspaces" in u

    def test_404(self, client, admin_auth_headers) -> None:
        assert client.get(f"/api/v1/admin/users/{uuid.uuid4()}", headers=admin_auth_headers).status_code == 404


@pytest.mark.integration
class TestBanUser:
    def test_ban(self, client, admin_auth_headers, seed_regular_user) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_regular_user}/ban", {"reason": "violation"}, admin_auth_headers, client)
        assert r.status_code == 200 and r.json()["data"]["user"]["is_banned"] is True

    def test_cannot_ban_self(self, client, admin_auth_headers, seed_admin) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_admin}/ban", {"reason": "test"}, admin_auth_headers, client)
        assert r.status_code == 422

    def test_already_banned(self, client, admin_auth_headers, seed_banned_user) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_banned_user}/ban", {"reason": "again"}, admin_auth_headers, client)
        assert r.status_code == 422

    def test_requires_super_admin(self, client, platform_auth_headers, seed_regular_user) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_regular_user}/ban", {"reason": "test"}, platform_auth_headers, client)
        assert r.status_code == 403

    def test_requires_reason(self, client, admin_auth_headers, seed_regular_user) -> None:
        assert _patch(f"/api/v1/admin/users/{seed_regular_user}/ban", {}, admin_auth_headers, client).status_code == 422


@pytest.mark.integration
class TestUnbanUser:
    def test_unban(self, client, admin_auth_headers, seed_banned_user) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_banned_user}/unban", {}, admin_auth_headers, client)
        assert r.status_code == 200 and r.json()["data"]["user"]["is_banned"] is False

    def test_not_banned(self, client, admin_auth_headers, seed_regular_user) -> None:
        assert _patch(f"/api/v1/admin/users/{seed_regular_user}/unban", {}, admin_auth_headers, client).status_code == 422


@pytest.mark.integration
class TestPromoteDemote:
    def test_promote(self, client, admin_auth_headers, seed_regular_user) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_regular_user}/promote-platform-admin", {}, admin_auth_headers, client)
        assert r.status_code == 200 and r.json()["data"]["user"]["is_platform_admin"] is True

    def test_demote(self, client, admin_auth_headers, seed_admin_platform_only) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_admin_platform_only}/demote-platform-admin", {}, admin_auth_headers, client)
        assert r.status_code == 200 and r.json()["data"]["user"]["is_platform_admin"] is False

    def test_promote_requires_super(self, client, platform_auth_headers, seed_regular_user) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_regular_user}/promote-platform-admin", {}, platform_auth_headers, client)
        assert r.status_code == 403

    def test_cannot_promote_self(self, client, admin_auth_headers, seed_admin) -> None:
        r = _patch(f"/api/v1/admin/users/{seed_admin}/promote-platform-admin", {}, admin_auth_headers, client)
        assert r.status_code == 422


# ── Workspaces ─────────────────────────────────────────────────────

@pytest.mark.integration
class TestListWorkspaces:
    def test_paginated(self, client, admin_auth_headers) -> None:
        r = client.get("/api/v1/admin/workspaces", headers=admin_auth_headers)
        d = r.json()["data"]
        assert r.status_code == 200 and "workspaces" in d and "total" in d

    def test_status_filter(self, client, admin_auth_headers) -> None:
        assert client.get("/api/v1/admin/workspaces?status=active", headers=admin_auth_headers).status_code == 200


@pytest.mark.integration
class TestGetWorkspaceDetail:
    def test_with_owner(self, client, admin_auth_headers, seed_workspace) -> None:
        r = client.get(f"/api/v1/admin/workspaces/{seed_workspace}", headers=admin_auth_headers)
        ws = r.json()["data"]["workspace"]
        assert r.status_code == 200 and ws["id"] == str(seed_workspace) and "owner" in ws

    def test_404(self, client, admin_auth_headers) -> None:
        assert client.get(f"/api/v1/admin/workspaces/{uuid.uuid4()}", headers=admin_auth_headers).status_code == 404


@pytest.mark.integration
class TestSuspendActivate:
    def test_suspend(self, client, admin_auth_headers, seed_workspace) -> None:
        r = _patch(f"/api/v1/admin/workspaces/{seed_workspace}/suspend", {"reason": "violation"}, admin_auth_headers, client)
        assert r.status_code == 200 and r.json()["data"]["workspace"]["status"] == "suspended"

    def test_activate(self, client, admin_auth_headers, seed_workspace) -> None:
        _patch(f"/api/v1/admin/workspaces/{seed_workspace}/suspend", {"reason": "test"}, admin_auth_headers, client)
        r = _patch(f"/api/v1/admin/workspaces/{seed_workspace}/activate", {}, admin_auth_headers, client)
        assert r.status_code == 200 and r.json()["data"]["workspace"]["status"] == "active"

    def test_suspend_requires_reason(self, client, admin_auth_headers, seed_workspace) -> None:
        assert _patch(f"/api/v1/admin/workspaces/{seed_workspace}/suspend", {}, admin_auth_headers, client).status_code == 422

    def test_suspend_requires_super(self, client, platform_auth_headers, seed_workspace) -> None:
        r = _patch(f"/api/v1/admin/workspaces/{seed_workspace}/suspend", {"reason": "test"}, platform_auth_headers, client)
        assert r.status_code == 403


# ── System flags ───────────────────────────────────────────────────

@pytest.mark.integration
class TestSystemFlags:
    def test_get(self, client, admin_auth_headers) -> None:
        r = client.get("/api/v1/admin/system-flags", headers=admin_auth_headers)
        assert r.status_code == 200 and "flags" in r.json()["data"]

    def test_update(self, client, admin_auth_headers) -> None:
        r = _patch("/api/v1/admin/system-flags/ai_enabled", {"value": {"enabled": False}, "reason": "test"}, admin_auth_headers, client)
        assert r.status_code == 200 and r.json()["data"]["flag"]["value"] == {"enabled": False}

    def test_update_requires_super(self, client, platform_auth_headers) -> None:
        r = _patch("/api/v1/admin/system-flags/ai_enabled", {"value": {"enabled": True}, "reason": "t"}, platform_auth_headers, client)
        assert r.status_code == 403


# ── Metrics & Usage ────────────────────────────────────────────────

@pytest.mark.integration
class TestMetrics:
    def test_get(self, client, admin_auth_headers) -> None:
        r = client.get("/api/v1/admin/metrics", headers=admin_auth_headers)
        d = r.json()["data"]
        assert r.status_code == 200 and "total_users" in d and "messages_today" in d


@pytest.mark.integration
class TestUsage:
    def test_get(self, client, admin_auth_headers) -> None:
        r = client.get("/api/v1/admin/usage", headers=admin_auth_headers)
        d = r.json()["data"]
        assert r.status_code == 200 and "top_by_messages" in d and "top_by_ai_calls" in d


# ── Audit log ──────────────────────────────────────────────────────

@pytest.mark.integration
class TestAuditLog:
    def test_empty(self, client, admin_auth_headers) -> None:
        r = client.get("/api/v1/admin/audit-log", headers=admin_auth_headers)
        d = r.json()["data"]
        assert r.status_code == 200 and "actions" in d and "total" in d

    def test_has_entries_after_action(self, client, admin_auth_headers, seed_regular_user) -> None:
        _patch(f"/api/v1/admin/users/{seed_regular_user}/ban", {"reason": "test"}, admin_auth_headers, client)
        r = client.get("/api/v1/admin/audit-log", headers=admin_auth_headers)
        d = r.json()["data"]
        assert d["total"] >= 1 and d["actions"][0]["action"] == "ban_user"

    def test_filter_by_action(self, client, admin_auth_headers) -> None:
        assert client.get("/api/v1/admin/audit-log?action=ban_user", headers=admin_auth_headers).status_code == 200
