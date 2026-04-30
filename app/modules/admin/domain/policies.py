"""Admin domain policies.

Policy functions are pure: they inspect state and raise exceptions when a
rule is violated. The application layer calls them before executing commands.
"""

from __future__ import annotations

import uuid

from app.shared.kernel.exceptions import ForbiddenException, ValidationException


def require_platform_admin(
    is_platform_admin: bool, is_super_admin: bool
) -> None:
    """Raise ForbiddenException unless the caller is a platform admin."""
    if not is_platform_admin and not is_super_admin:
        raise ForbiddenException("Platform admin privileges required")


def require_super_admin(is_super_admin: bool) -> None:
    """Raise ForbiddenException unless the caller is a super admin."""
    if not is_super_admin:
        raise ForbiddenException("Super admin privileges required")


def cannot_target_self(admin_id: uuid.UUID, target_id: uuid.UUID) -> None:
    """Raise ValidationException if the admin targets themselves."""
    if admin_id == target_id:
        raise ValidationException("Cannot perform this action on yourself")


def cannot_ban_super_admin(target_is_super: bool, admin_is_super: bool) -> None:
    """Raise ForbiddenException if a non-super admin tries to ban a super admin."""
    if target_is_super and not admin_is_super:
        raise ForbiddenException(
            "Only a super admin can ban another super admin"
        )
