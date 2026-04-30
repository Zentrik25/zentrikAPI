from __future__ import annotations

import uuid

import pytest

from app.modules.admin.domain.policies import (
    cannot_ban_super_admin,
    cannot_target_self,
    require_platform_admin,
    require_super_admin,
)
from app.shared.kernel.exceptions import ForbiddenException, ValidationException


@pytest.mark.unit
class TestRequirePlatformAdmin:
    def test_allows_platform_admin(self) -> None:
        require_platform_admin(is_platform_admin=True, is_super_admin=False)

    def test_allows_super_admin(self) -> None:
        require_platform_admin(is_platform_admin=False, is_super_admin=True)

    def test_rejects_regular_user(self) -> None:
        with pytest.raises(ForbiddenException, match="Platform admin"):
            require_platform_admin(is_platform_admin=False, is_super_admin=False)


@pytest.mark.unit
class TestRequireSuperAdmin:
    def test_allows_super_admin(self) -> None:
        require_super_admin(is_super_admin=True)

    def test_rejects_platform_admin_only(self) -> None:
        with pytest.raises(ForbiddenException, match="Super admin"):
            require_super_admin(is_super_admin=False)


@pytest.mark.unit
class TestCannotTargetSelf:
    def test_blocks_self_target(self) -> None:
        uid = uuid.uuid4()
        with pytest.raises(ValidationException, match="yourself"):
            cannot_target_self(uid, uid)

    def test_allows_different_user(self) -> None:
        cannot_target_self(uuid.uuid4(), uuid.uuid4())


@pytest.mark.unit
class TestCannotBanSuperAdmin:
    def test_blocks_non_super_banning_super(self) -> None:
        with pytest.raises(ForbiddenException, match="super admin"):
            cannot_ban_super_admin(target_is_super=True, admin_is_super=False)

    def test_allows_super_banning_super(self) -> None:
        cannot_ban_super_admin(target_is_super=True, admin_is_super=True)

    def test_allows_banning_regular_user(self) -> None:
        cannot_ban_super_admin(target_is_super=False, admin_is_super=False)
