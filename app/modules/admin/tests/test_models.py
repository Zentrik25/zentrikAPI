from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.modules.admin.infrastructure.models import AdminActionModel, SystemFlagModel


@pytest.mark.unit
class TestAdminActionModel:
    def test_create_admin_action(self) -> None:
        action = AdminActionModel(
            id=uuid.uuid4(),
            admin_user_id=uuid.uuid4(),
            action="ban_user",
            target_type="user",
            target_id=uuid.uuid4(),
            reason="Abuse",
            action_metadata={"note": "test"},
            ip_address="127.0.0.1",
            user_agent="pytest",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        assert action.action == "ban_user"
        assert action.target_type == "user"
        assert action.action_metadata == {"note": "test"}


@pytest.mark.unit
class TestSystemFlagModel:
    def test_create_system_flag(self) -> None:
        flag = SystemFlagModel(
            id=uuid.uuid4(),
            key="ai_enabled",
            value={"enabled": True},
            description="AI toggle",
            updated_by=uuid.uuid4(),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        assert flag.key == "ai_enabled"
        assert flag.value == {"enabled": True}
