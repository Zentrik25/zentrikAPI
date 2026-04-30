from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class User:
    id: uuid.UUID
    email: str
    password_hash: str
    full_name: str
    email_verified: bool = False
    is_active: bool = True
    is_platform_admin: bool = False
    is_super_admin: bool = False
    is_banned: bool = False
    banned_at: datetime | None = None
    banned_reason: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def deactivate(self) -> None:
        self.is_active = False

    def activate(self) -> None:
        self.is_active = True

    def verify_email(self) -> None:
        self.email_verified = True

    def ban(self, reason: str | None = None) -> None:
        self.is_banned = True
        self.banned_at = datetime.utcnow()
        self.banned_reason = reason

    def unban(self) -> None:
        self.is_banned = False
        self.banned_at = None
        self.banned_reason = None

    def promote_to_platform_admin(self) -> None:
        self.is_platform_admin = True

    def demote_from_platform_admin(self) -> None:
        self.is_platform_admin = False
        self.is_super_admin = False

    def promote_to_super_admin(self) -> None:
        self.is_platform_admin = True
        self.is_super_admin = True

    def demote_from_super_admin(self) -> None:
        self.is_super_admin = False


@dataclass
class RefreshToken:
    id: uuid.UUID
    user_id: uuid.UUID
    token_hash: str
    expires_at: datetime
    created_at: datetime | None = None
    revoked_at: datetime | None = None

    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    def revoke(self) -> None:
        self.revoked_at = datetime.utcnow()
