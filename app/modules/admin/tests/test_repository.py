from __future__ import annotations

import uuid

import pytest

from app.modules.admin.infrastructure.repository import AdminRepository


@pytest.mark.integration
class TestAdminRepositoryUsers:
    async def test_list_users_empty(self, db_session) -> None:
        repo = AdminRepository(db_session)
        users, total = await repo.list_users()
        assert total >= 0
        assert isinstance(users, list)

    async def test_get_nonexistent_user(self, db_session) -> None:
        repo = AdminRepository(db_session)
        user = await repo.get_user(uuid.uuid4())
        assert user is None

    async def test_list_users_with_filters(self, db_session, seed_admin, seed_regular_user) -> None:
        repo = AdminRepository(db_session)
        users, total = await repo.list_users(is_platform_admin=True)
        assert total >= 1
        assert all(u.is_platform_admin for u in users)

    async def test_get_existing_user(self, db_session, seed_regular_user) -> None:
        repo = AdminRepository(db_session)
        user = await repo.get_user(seed_regular_user)
        assert user is not None
        assert user.id == seed_regular_user
        assert user.email == "user@zentrik.ai"

    async def test_update_user_ban(self, db_session, seed_regular_user) -> None:
        repo = AdminRepository(db_session)
        user = await repo.update_user(
            seed_regular_user, is_banned=True, banned_reason="test ban"
        )
        assert user is not None
        assert user.is_banned is True
        assert user.banned_reason == "test ban"


@pytest.mark.integration
class TestAdminRepositoryWorkspaces:
    async def test_list_workspaces(self, db_session, seed_workspace) -> None:
        repo = AdminRepository(db_session)
        wss, total = await repo.list_workspaces()
        assert total >= 1

    async def test_get_existing_workspace(self, db_session, seed_workspace) -> None:
        repo = AdminRepository(db_session)
        ws = await repo.get_workspace(seed_workspace)
        assert ws is not None
        assert ws.id == seed_workspace

    async def test_suspend_workspace(self, db_session, seed_workspace) -> None:
        repo = AdminRepository(db_session)
        ws = await repo.update_workspace(
            seed_workspace,
            status="suspended",
            suspended_reason="violation",
        )
        assert ws is not None
        assert ws.status == "suspended"
        assert ws.suspended_reason == "violation"


@pytest.mark.integration
class TestAdminRepositoryFlags:
    async def test_upsert_and_get_flag(self, db_session) -> None:
        repo = AdminRepository(db_session)
        flag = await repo.upsert_flag(
            key="test_flag", value={"enabled": True}, description="A test"
        )
        assert flag.key == "test_flag"
        assert flag.value == {"enabled": True}

        retrieved = await repo.get_flag("test_flag")
        assert retrieved is not None
        assert retrieved.key == "test_flag"

    async def test_get_all_flags(self, db_session) -> None:
        repo = AdminRepository(db_session)
        await repo.upsert_flag(key="f1", value={"a": 1})
        await repo.upsert_flag(key="f2", value={"b": 2})
        flags = await repo.get_all_flags()
        keys = {f.key for f in flags}
        assert "f1" in keys
        assert "f2" in keys


@pytest.mark.integration
class TestAdminRepositoryAudit:
    async def test_log_and_list_actions(self, db_session, seed_admin) -> None:
        repo = AdminRepository(db_session)
        await repo.log_action(
            admin_user_id=seed_admin,
            action="test_action",
            target_type="user",
            target_id=uuid.uuid4(),
            reason="testing",
            ip_address="127.0.0.1",
        )
        actions, total = await repo.list_actions()
        assert total >= 1
        assert actions[0].action == "test_action"


@pytest.mark.integration
class TestAdminRepositoryMetrics:
    async def test_system_metrics(self, db_session, seed_admin, seed_regular_user, seed_workspace) -> None:
        repo = AdminRepository(db_session)
        metrics = await repo.get_system_metrics()
        assert metrics.total_users >= 2
        assert metrics.total_workspaces >= 1
